from src.bcp.bcp_problem import BCPProblem


class BCPEncoderFactory:
    _registry = {}

    @classmethod
    def register(cls, name: str):
        """Decorator chỉ nhận vào tên của encoder"""

        def decorator(encoder_cls):
            cls._registry[name.lower()] = encoder_cls
            return encoder_cls

        return decorator

    @classmethod
    def create(cls, name: str, bcp_problem: BCPProblem):
        """Khởi tạo encoder tương ứng và truyền bcp_problem vào"""
        encoder_cls = cls._registry.get(name.lower())
        if not encoder_cls:
            raise ValueError(f"Không tìm thấy encoder với tên: '{name}'")

        # Khởi tạo đối tượng encoder
        return encoder_cls(bcp_problem)