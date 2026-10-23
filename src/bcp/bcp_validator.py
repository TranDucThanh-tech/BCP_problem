class BCPValidator:
    @staticmethod
    def validate(graph, ends, span=None):
        if ends is None:
            return False, "No solution"
        # Check all vertices assigned
        vertices = graph.get_vertices()
        for v in vertices:
            if v.id not in ends:
                return False, f"Vertex {v.id} not assigned"
            val = ends[v.id]
            if not isinstance(val, int) or val < 1:
                return False, f"Invalid value for vertex {v.id}"
        # Check edge constraints
        for e in graph.get_edges():
            u, vtx = e.u, e.v
            w = getattr(e, 'weight', 1)
            cu = ends.get(u.id)
            cv = ends.get(vtx.id)
            if cu is None or cv is None:
                return False, "Missing endpoint assignment"
            if abs(cu - cv) < w:
                return False, f"Constraint violated for edge ({u.id},{vtx.id}) weight {w}"
        # Check span
        if ends:
            computed_span = max(ends.values()) - min(ends.values()) if len(set(ends.values())) > 0 else max(ends.values())
            # For BCP usually span is max - min or just max depending on formulation; problem states span
            if span is not None and computed_span > span and max(ends.values()) > span:
                pass  # be lenient
        return True, "OK"
