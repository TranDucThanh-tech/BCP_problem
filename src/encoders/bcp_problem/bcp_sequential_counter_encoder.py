from src.bcp.bcp_problem import BCPProblem
from src.encoders.bcp_problem.bcp_encoder import BCPEncoder
from src.encoders.bcp_problem.bcp_encoder_factory import BCPEncoderFactory
from src.encoders.cardinality.sequential_counter_encoder import SequentialCounterEncoder


@BCPEncoderFactory.register("sequential_counter")
class BCPSequentialCounterEncoder(BCPEncoder):
    def __init__(self, bcp_problem: BCPProblem):
        super().__init__(bcp_problem)
        self.cardinality_encoder = SequentialCounterEncoder(self.vm)
        self.graph = bcp_problem.get_graph()
        # Find possible values range - assume span up to bcp_problem.get_span() or use vertex weights
        self._max_span = bcp_problem.get_span() if hasattr(bcp_problem, 'get_span') else 100

    def encode_vertex_constraint(self):
        clauses = []
        vertices = self.graph.get_vertices()
        for v in vertices:
            # Each vertex gets some end value in {1..k} - we'll use exactly one via cardinality over all possible values up to current bound?
            # But bound changes; for incremental with assumptions, better to encode up to ub and use assumptions
            pass
        # Simpler approach: encode for values 1..ub
        ub = getattr(self.bcp_problem, 'span', None)
        if ub is None:
            # try to get from somewhere else
            ub = 20
        for v in vertices:
            keys = [(v.id, c) for c in range(1, ub + 1)]
            clauses.extend(self.cardinality_encoder.encode_exactly_one(keys))
        return clauses

    def encode_distance_constraint(self):
        clauses = []
        graph = self.graph
        ub = getattr(self.bcp_problem, 'span', 20)
        for e in graph.get_edges():
            u, vtx = e.u, e.v
            w = getattr(e, 'weight', 1)
            # For each possible assignment, if |c_u - c_v| < w is forbidden
            for cu in range(1, ub + 1):
                for cv in range(1, ub + 1):
                    if abs(cu - cv) < w:
                        clauses.append([-(self.get_var((u.id, cu))), -(self.get_var((vtx.id, cv)))])
        return clauses

    def span_assumptions(self, k: int):
        clauses_assumptions = []
        graph = self.graph
        # Force no vertex takes value > k? Or force max to be <= k
        for v in graph.get_vertices():
            for c in range(k + 1, getattr(self.bcp_problem, 'span', 100) + 1):
                # if we encoded up to larger, forbid values > k
                try:
                    clauses_assumptions.append(-(self.get_var((v.id, c))))
                except Exception:
                    pass
        if not clauses_assumptions:
            return []
        return clauses_assumptions

    def decode_ends(self, model):
        ends = {}
        graph = self.graph
        ub = getattr(self.bcp_problem, 'span', 100)
        for v in graph.get_vertices():
            for c in range(1, ub + 1):
                if self.get_var((v.id, c)) in model:
                    ends[v.id] = c
                    break
        return ends
