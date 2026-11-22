import pytest
from src.variables.variable_manager import VariableManager


def test_variable_manager_allocation():
    vm = VariableManager()
    v1 = vm.get_var(("X", 1, 1))
    v2 = vm.get_var(("X", 1, 2))
    v3 = vm.get_var(("X", 1, 1))  # Duplicate key should yield same ID

    assert v1 == 1
    assert v2 == 2
    assert v3 == 1
    assert vm.num_variables() == 2
    assert vm.number_of_variables() == 2  # Alias test


def test_variable_manager_decode():
    vm = VariableManager()
    v1 = vm.get_var(("X", 1, 1))

    is_pos, key = vm.decode(v1)
    assert is_pos is True
    assert key == ("X", 1, 1)

    is_pos, key = vm.decode(-v1)
    assert is_pos is False
    assert key == ("X", 1, 1)


def test_variable_manager_unknown_variable():
    vm = VariableManager()
    with pytest.raises(KeyError):
        vm.get_variable(999)
