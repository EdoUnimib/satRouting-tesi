import constants
from direction import Direction
from flow import Flow
from ground_station import GroundStation
import utils
from strategy import Strategy
import environment as env

class Link:
    def __init__(self, parent_sat, capacity):
        self._parent = parent_sat
        self.target = None
        self.flows: dict[int, Flow] = {}
        self.capacity = capacity #Gbps

    def _set_target(self, target):
        self.target = target

    def is_active(self) -> bool:
        return self.target != None

    @property
    def target_name(self):
        """Returns the name of the link target, handling both single objects and lists."""
        raise NotImplementedError("Subclasses must implement target_name")
        
    @property
    def primary_target(self):
        """Returns the primary target object, handling both single objects and lists."""
        raise NotImplementedError("Subclasses must implement primary_target")

    #calculate remaining available bandwidth
    def get_available_bandwidth(self) -> float:
        return self.capacity - sum([flow.rate for flow in self.flows.values()])
    
    #send flows 
    def send_flow(self, flow: Flow, routing_decisions=None):
        if flow.alias_id not in self.flows.keys():
            raise RuntimeError("Resources needs to be reserved before sending flow " + str(flow.id) + " with alias id " + str(flow.alias_id))
        if routing_decisions == None or isinstance(self.target, GroundStation):
            self.target.open_flow(flow.clone())
        else:
            self.target.open_flow(flow.clone(), routing_decisions)

    #close flows
    def close_flow(self, flow: Flow):
        if self.flows.pop(flow.alias_id, None) is None:
            return

        self.target.close_flow(flow.clone())
        alpha = 0.5
        measured_utilization = 1 - self.get_available_bandwidth() / self.capacity
        self.state = alpha * measured_utilization + (1 - alpha) * self.state

        if (constants.ROUTING_STRATEGY in constants.SOURCE_STRATEGIES_EXCEPT_DIJKSTRA
                and env.main_graph is not None and self.target is not None):
            t_name = self.target_name
            if isinstance(t_name, str):
                t_name = t_name.upper()
            if env.main_graph.has_edge(self._parent.get_name(), t_name):
                env.main_graph[self._parent.get_name()][t_name]['available_bandwidth'] = self.get_available_bandwidth()
                
    #manage reservation of bandwidth
    def reserve_bandwidth(self, flow: Flow) -> bool:
        if self.get_available_bandwidth() >= flow.rate:
            self.flows[flow.alias_id] = flow
            self.state = 1 - self.get_available_bandwidth() / self.capacity
            if constants.ROUTING_STRATEGY in constants.SOURCE_STRATEGIES_EXCEPT_DIJKSTRA:
                t_name = self.target_name
                if isinstance(t_name, str):
                    t_name = t_name.upper()

                if env.main_graph.has_edge(self._parent.get_name(), t_name):
                    env.main_graph[self._parent.get_name()][t_name]['available_bandwidth'] = self.get_available_bandwidth()
                    print(f"[DEBUG] Updated bandwidth on graph: {self._parent.get_name()} <-> {t_name} now {env.main_graph[self._parent.get_name()][t_name]['available_bandwidth']} Gbps")
            return True
        else:
            return False

class LaserLink(Link):
    def __init__(self, parent_sat):
        super().__init__(parent_sat, constants.SATELLITE_LINK_CAPACITY)
        self.lat = None
        self.lon = None
        self.state = None

    @property
    def target_name(self):
        return self.target.get_name() if self.target else "NONE"
        
    @property
    def primary_target(self):
        return self.target

    def point_to_sat(self, sat) -> list[Flow]:
        leftovers = []
        flow_ids = list(self.flows.keys())
        for alias_id in flow_ids:
            if alias_id in self.flows: # Double-check to avoid KeyError if closed recursively
                flow = self.flows[alias_id]
                leftovers.append(flow.clone())
                # The parent will call link.close_flow which removes it from self.flows
                self._parent._close_internal_flow(alias_id)
        
        # Cleanup any stragglers that weren't popped by _close_internal_flow
        self.flows.clear()
        
        self.lat = sat.get_latitude()
        self.lon = sat.get_longitude()
        self.state = 0.0
        self._set_target(sat)
        return leftovers 
    
    #put link in idle state
    def idle(self) -> list[Flow]:
        leftovers = []
        flow_ids = list(self.flows.keys())
        for alias_id in flow_ids:
            if alias_id in self.flows:
                flow = self.flows[alias_id]
                leftovers.append(flow.clone())
                self._parent._close_internal_flow(alias_id)
            
        self.flows.clear()
        self._set_target(None) # Set to None AFTER processing flows
        self.lat = None
        self.lon = None
        self.state = None
        return leftovers
    
    #update coordinates and state
    def update(self, lat, lon, state):
        self.lat = lat
        self.lon = lon
        self.state = state

    def send_update(self, lat, lon, state, dir: Direction):
        if self.is_active():
            self.target.update_link_info(lat, lon, state, dir)

    def unlink(self, dir: Direction):
        if self.is_active():
            self.target.remove_link(dir, False)

class RadioLink(Link):
    def __init__(self, parent_sat):
        super().__init__(parent_sat, constants.GROUND_STATION_LINK_CAPACITY)
        self.target: list[GroundStation] = []
        self.state = 0.0

    @property
    def target_name(self):
        return self.target[0].get_name() if self.target else "NONE"
        
    @property
    def primary_target(self):
        return self.target[0] if self.target else None

    #connect link to GS
    def attach_to_gs(self, gs):
        if not(self.target.__contains__(gs)):
            self.target.append(gs)

    #disconnect link from GS
       # disconnect link from a single GS (only flows headed to that GS)
    def detach_gs(self, gs):
        leftovers = []
        if gs in self.target:
            flow_aliases = [
                alias_id for alias_id, flow in list(self.flows.items())
                if flow.destination[0] == gs.lat and flow.destination[1] == gs.lon
            ]
            for alias_id in flow_aliases:
                if alias_id in self.flows:
                    flow = self.flows[alias_id]
                    leftovers.append(flow.clone())
                    self._parent._close_internal_flow(alias_id)
            self.target.remove(gs)
        return leftovers

    # disconnect link from all GS
    def detach_from_all(self):
        leftovers = []
        for alias_id in list(self.flows.keys()):
            if alias_id in self.flows:
                flow = self.flows[alias_id]
                leftovers.append(flow.clone())
                self._parent._close_internal_flow(alias_id)
        self.target.clear()
        return leftovers

    def get_attached_gs(self) -> list[GroundStation]:
        return self.target

    # send flow
    def send_flow(self, flow: Flow, routing_decisions=None):
        if flow.alias_id not in self.flows.keys():
            raise RuntimeError("Resources needs to be reserved before sending flow " + str(flow.id) + " with alias id " + str(flow.alias_id))
        for gs in self.target:
            gs.open_flow(flow.clone())

    # close flow
    def close_flow(self, flow: Flow):
        if self.flows.pop(flow.alias_id, None) is None:
            return
        self.state = 1 - self.get_available_bandwidth() / self.capacity
        for gs in self.target:
            gs.close_flow(flow.clone())