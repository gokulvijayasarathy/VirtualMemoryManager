import os

import pytest
from memory_manager import MemoryManager, MemoryBlock


class TestMemoryBlock:
    def test_create_block(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2], _token=memory_manager_token)
        assert block.size == 3
        assert block.buffer_indices == [0, 1, 2]
        assert block.data is None

    def test_write_success(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2, 3, 4], _token=memory_manager_token)
        block.write("hello")
        assert block.data == "hello"

    def test_write_overflow(self, memory_manager_token):
        block = MemoryBlock([0, 1], _token=memory_manager_token)
        with pytest.raises(MemoryError):
            block.write("toolong")

    def test_write_to_freed_block(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2], _token=memory_manager_token)
        block.delete()
        with pytest.raises(MemoryError):
            block.write("data")

    def test_delete(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2], _token=memory_manager_token)
        block.delete()
        assert block.size == 0
        assert block.buffer_indices is None

    def test_write_exact_size(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2, 3, 4], _token=memory_manager_token)
        block.write("hello")  # 5 chars to 5-byte block
        assert block.data == "hello"

    def test_write_empty_string(self, memory_manager_token):
        block = MemoryBlock([0, 1, 2], _token=memory_manager_token)
        block.write("")
        assert block.data == ""

    def test_write_one_byte(self, memory_manager_token):
        block = MemoryBlock([0], _token=memory_manager_token)
        block.write("x")
        assert block.data == "x"

    def test_read_successfully(self, memory_manager_token):
        block = MemoryBlock([0], _token=memory_manager_token)
        block.write("x")
        assert block.read() == "x"

    def test_read_on_deleted_block(self, memory_manager_token):
        block = MemoryBlock([0], _token=memory_manager_token)
        block.write("x")
        block.delete()

        with pytest.raises(MemoryError):
            block.read()

    def test_block_creation_without_token(self):
        with pytest.raises(ValueError):
            MemoryBlock([0])


class TestMemoryManager:

    def test_init_valid(self):
        mgr = MemoryManager(100)
        assert mgr.buffer_size == 100
        assert mgr.available_memory_size == 100

    def test_init_invalid(self):
        with pytest.raises(MemoryError):
            MemoryManager(0)
        with pytest.raises(MemoryError):
            MemoryManager(-10)

    def test_alloc_success(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(20)
        assert block.size == 20
        assert mgr.available_memory_size == 80

    def test_alloc_zero_size(self):
        mgr = MemoryManager(100)
        with pytest.raises(ValueError):
            mgr.alloc(0)

    def test_alloc_negative_size(self):
        mgr = MemoryManager(100)
        with pytest.raises(ValueError):
            mgr.alloc(-5)

    def test_alloc_exceeds_available(self):
        mgr = MemoryManager(50)
        with pytest.raises(MemoryError):
            mgr.alloc(100)

    def test_free_success(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(20)
        mgr.free(block)
        assert mgr.available_memory_size == 100
        assert block.buffer_indices is None

    def test_free_unidentified_block(self, memory_manager_token):  # Add parameter
        mgr = MemoryManager(100)
        fake_block = MemoryBlock([0, 1, 2], _token=memory_manager_token)
        with pytest.raises(ValueError):
            mgr.free(fake_block)

    def test_free_none_block(self):
        mgr = MemoryManager(100)
        with pytest.raises(ValueError):
            mgr.free(None)

    def test_double_free(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(10)
        mgr.free(block)
        with pytest.raises(ValueError):
            mgr.free(block)

    def test_guard_rail_double_free_indices(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(20)
        mgr.free(block)
        # Try to add same indices again
        with pytest.raises(ValueError, match="already free"):
            mgr._add_memory_to_buffer(list(range(20)))

    def test_multiple_allocs_and_frees(self):
        mgr = MemoryManager(100)
        b1 = mgr.alloc(20)
        b2 = mgr.alloc(30)
        b3 = mgr.alloc(10)
        assert mgr.available_memory_size == 40

        mgr.free(b2)
        assert mgr.available_memory_size == 70

        mgr.free(b1)
        assert mgr.available_memory_size == 90

        mgr.free(b3)
        assert mgr.available_memory_size == 100

    def test_alloc_after_free(self):
        mgr = MemoryManager(100)
        b1 = mgr.alloc(50)
        mgr.free(b1)
        b2 = mgr.alloc(30)
        assert b2.size == 30

    def test_alloc_entire_buffer(self):
        mgr = MemoryManager(50)
        block = mgr.alloc(50)
        assert mgr.available_memory_size == 0
        assert block.size == 50

    def test_alloc_one_byte(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(1)
        assert block.size == 1
        assert mgr.available_memory_size == 99

    def test_buffer_indices_correctness(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(20)
        assert block.buffer_indices == list(range(20))

    def test_available_indices_after_alloc(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(20)
        assert mgr.available_indices == list(range(20, 100))

    def test_available_indices_after_free(self):
        mgr = MemoryManager(50)
        block = mgr.alloc(20)
        mgr.free(block)
        assert len(mgr.available_indices) == 50

    def test_blocks_tracking(self):
        mgr = MemoryManager(100)
        b1 = mgr.alloc(10)
        b2 = mgr.alloc(10)
        assert len(mgr.blocks) == 2
        mgr.free(b1)
        assert len(mgr.blocks) == 1

    def test_free_in_reverse_order(self):
        mgr = MemoryManager(100)
        b1 = mgr.alloc(20)
        b2 = mgr.alloc(20)
        b3 = mgr.alloc(20)
        mgr.free(b3)
        mgr.free(b2)
        mgr.free(b1)
        assert mgr.available_memory_size == 100

    def test_freed_block_data_cleared(self):
        mgr = MemoryManager(100)
        block = mgr.alloc(10)
        block.write("data")
        mgr.free(block)
        assert block.data is None

    def test_memory_reuse_after_free(self):
        mgr = MemoryManager(50)
        b1 = mgr.alloc(20)
        mgr.free(b1)
        b2 = mgr.alloc(20)
        assert b2.buffer_indices == list(range(20, 40))

    def test_state_consistency(self):
        mgr = MemoryManager(100)
        b1 = mgr.alloc(30)
        b2 = mgr.alloc(20)
        total_allocated = 30 + 20
        assert mgr.available_memory_size + total_allocated == 100
