from typing import Hashable

from src.encoders.cardinality.cardinality_encoder import CardinalityEncoder


class OrderEncoder(CardinalityEncoder):

    def encode_alo(self, keys: list[Hashable]) -> list[list[int]]:
        variables = [self.get_var(key) for key in keys]
        return [variables] if variables else [[]]

    def _definition(self, keys: list[Hashable]) -> list[list[int]]:
        size = len(keys)
        variables = [self.get_var(key) for key in keys]

        def g_var(i: int) -> int:
            if i == size:               # G_n chính là x_n, không cần biến mới
                return variables[-1]
            return self.get_var(("G", tuple(keys), i))

        clauses = []
        # G_{n+1} luôn sai nên i = n là tầm thường -> chỉ chạy đến n-1
        for i in range(1, size):
            x = variables[i - 1]
            g_i = g_var(i)
            g_next = g_var(i + 1)

            # X_i <-> (G_i AND NOT G_{i+1})
            clauses.append([-x, g_i])
            clauses.append([-x, -g_next])
            clauses.append([-g_i, g_next, x])

            # Tính đơn điệu: G_{i+1} -> G_i
            clauses.append([-g_next, g_i])

        return clauses

    def encode_amo(self, keys: list[Hashable]) -> list[list[int]]:
        if len(keys) == 0:
            return [[]]
        return self._definition(keys)

    def encode_exactly_one(self, keys: list[Hashable]) -> list[list[int]]:
        if len(keys) == 0:
            return [[]]
        clauses = self._definition(keys)
        clauses.append([self.get_var(("G", tuple(keys), 1)) if len(keys) > 1
                        else self.get_var(keys[0])])   # G_1 luôn đúng
        return clauses