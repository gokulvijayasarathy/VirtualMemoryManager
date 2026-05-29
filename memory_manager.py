from typing import List
import os
from dotenv import load_dotenv

__all__ = ['MemoryManager', 'MemoryBlock']

load_dotenv()
_MEMORY_BLOCK_TOKEN = os.environ["MEMORY_MANAGER_TOKEN"]  # Secret token only MemoryManager has

class MemoryBlock:
    def __init__(self, buffer_indices: list, _token=None):
        if _token != _MEMORY_BLOCK_TOKEN:
            raise ValueError("MemoryBlock can only be created via MemoryManager.alloc()")
        self.size = len(buffer_indices)
        self.buffer_indices = buffer_indices
        self.data = None

    def write(self, data: str):
        if self.buffer_indices is None:
            raise MemoryError("Cannot write into this block. No memory allocated")
        if len(data) > self.size:
            raise MemoryError("Cannot write into this block. Memory size exceeded")
        self.data = data

    def read(self):
        if self.buffer_indices is None:
            raise MemoryError("Cannot read from this block. No memory allocated")
        return self.data

    def delete(self):
        self.size = 0
        self.buffer_indices = None
        self.data = None


class MemoryManager:
    def __init__(self, buffer_size: int):
        if buffer_size <= 0:
            raise MemoryError("Buffer size needs to be a positive integer")
        self.buffer_size = buffer_size
        self.available_indices = [i for i in range(buffer_size)]
        self.available_memory_size = buffer_size
        self.blocks = set()

    def alloc(self, size: int) -> MemoryBlock:
        if size <= 0:
            raise ValueError("Size needs to be a positive integer")

        if size > self.available_memory_size:
            raise MemoryError("Given size cannot be allocated due to lack of buffer size")

        memory_indices_to_allocate = self._retrieve_available_memory_from_buffer(size)
        block = MemoryBlock(memory_indices_to_allocate, _MEMORY_BLOCK_TOKEN)
        self.blocks.add(id(block))
        return block

    def free(self, block: MemoryBlock):
        if block is None:
            raise ValueError("Block cannot be None")
        if id(block) not in self.blocks:
            raise ValueError("Block does not exists. Cannot free unidentified block")
        self._add_memory_to_buffer(block.buffer_indices)
        self.blocks.remove(id(block))
        block.delete()

    def _retrieve_available_memory_from_buffer(self, size: int) -> List:
        self.available_memory_size -= size
        allocated_memory = self.available_indices[0:size]
        self.available_indices = self.available_indices[size:]
        return allocated_memory

    def _add_memory_to_buffer(self, memory_indices: list):
        # Guard rail: check for double-free
        overlap = set(memory_indices) & set(self.available_indices)
        if overlap:
            raise ValueError(f"Cannot free memory that's already free: {overlap}")
        self.available_memory_size += len(memory_indices)
        self.available_indices.extend(memory_indices)


if __name__ == "__main__":
    # Initialize a 5-byte buffer
    mm = MemoryManager(5)

    # Allocate 5 blocks of 1 byte each
    b1 = mm.alloc(1)  # Buffer: [X----]
    b2 = mm.alloc(1)  # Buffer: [XX---]
    b3 = mm.alloc(1)  # Buffer: [XXX--]
    b4 = mm.alloc(1)  # Buffer: [XXXX-]
    b5 = mm.alloc(1)  # Buffer: [XXXXX]

    # Write the char "a" to the byte in `b1`
    # Read "a" from `b1`
    b1.write("a")
    print(b1.read())  # Output: "a"

    # Write the char "z" to the byte in `b2`
    b2.write("z")
    #    Read "z" from `b2`

    print(b2.read())  # Output: "z"

    # Free the 2nd and 4th allocations
    mm.free(b2)  # Buffer: [X-XXX]
    mm.free(b4)  # Buffer: [X-X-X] (2 gaps)

    try:
        b2.read()  # This will raise an error since `b2` is freed
    except MemoryError as e:
        print(f"Error: {e}")
    try:
        b4.read()  # This will raise an error since `b4` is freed
    except MemoryError as e:
        print(f"Error: {e}")

    # Now we can't read/write the data in `b2` and `b4`

    # Allocate a 2-byte block
    b6 = mm.alloc(2)  # Buffer: [XXXXX] (uses freed space)

    b6.write("xy")  # Write "xy" to `b6`
    print(b6.read())  # Output: "xy"
