# Virtual Memory Manager

A Python-based virtual memory manager with built-in guard rails to prevent invalid memory operations and enforce safe allocation patterns.

## Overview

This project implements a simple but robust memory management system that mimics operating system virtual memory allocation. It ensures that memory blocks can only be created through the manager and includes multiple layers of validation to prevent common memory management errors like double-free and use-after-free bugs.

## Technical Specification

### Design Choices & Rationale

#### 1. **Sentinel Token Pattern for MemoryBlock Creation**
- **Why**: Prevents external code from creating invalid `MemoryBlock` instances
- **How**: Uses a secret token (`MEMORY_MANAGER_TOKEN`) loaded from `.env` that only `MemoryManager` knows
- **Benefit**: Enforces the constraint that all blocks must be created via `MemoryManager.alloc()`
- **Implementation**: Compares token value (`!=`) not object identity (`is not`)

#### 2. **Block ID Tracking**
- **Why**: Distinguishes between blocks allocated by the manager vs. fake/invalid blocks
- **How**: Stores `id(block)` in a `set` when allocated, validates on free
- **Benefit**: Detects and rejects attempts to free unidentified blocks
- **Trade-off**: Python's `id()` is memory address; not guaranteed across multiple calls to same object in all implementations (though stable in CPython)

#### 3. **Guard Rail: Double-Free Detection**
- **Why**: Prevents freeing the same memory indices twice
- **How**: Before returning memory to pool, checks `overlap = set(memory_indices) & set(self.available_indices)`
- **Benefit**: Catches logic errors where freed memory is added back twice, corrupting the available pool
- **Implementation**: Line 74-76 in `_add_memory_to_buffer()`

#### 4. **Use-After-Free Prevention**
- **Why**: Prevents reading/writing to freed blocks
- **How**: On free, `block.delete()` sets `buffer_indices = None`; `write()` and `read()` check for this
- **Benefit**: Raises `MemoryError` instead of silent data corruption

### Data Structures

| Structure | Type | Purpose | Complexity |
|-----------|------|---------|-----------|
| `available_indices` | `list` | Tracks free memory locations | O(n) insert/delete, O(1) slice |
| `available_memory_size` | `int` | Quick lookup of available bytes | O(1) |
| `blocks` | `set` | Track allocated block IDs | O(1) lookup/insert/delete |
| `buffer_indices` | `list` | Indices within a MemoryBlock | O(n) for validation |

### Algorithm: Sequential Allocation

```
alloc(size):
  1. Validate size > 0
  2. Check available >= size
  3. Take first `size` indices from available_indices
  4. Create MemoryBlock with those indices
  5. Track block ID in self.blocks
  6. Return block

free(block):
  1. Validate block ID in self.blocks
  2. Check for double-free (indices overlap with available)
  3. Return indices to available pool
  4. Remove block ID from tracking
  5. Delete block contents
```

**Time Complexity:**
- `alloc()`: O(n) due to list slicing and set operations
- `free()`: O(n) for set intersection check
- `write()`: O(1) for size check, O(n) for data assignment

### Trade-offs & Limitations

#### Current Trade-offs

| Choice | Pros | Cons | Mitigation |
|--------|------|------|-----------|
| **List for `available_indices`** | Preserves order, simple iteration | O(n) validation | Could use set (future) |
| **Sequential allocation** | Simple, predictable | Internal fragmentation | Not needed for this scope |
| **Block ID tracking** | Fast validation | Not thread-safe | Doc notes this limitation |
| **Sentinel token from .env** | Flexible configuration | Requires setup | Documented in README |

#### Known Limitations

1. **Not thread-safe**: Concurrent alloc/free calls can corrupt state
   - Solution: Add threading locks or async support (future improvement)

2. **No persistence**: Memory state lost on restart
   - Solution: Serialize blocks to disk (future improvement)

3. **No defragmentation**: External fragmentation grows over time
   - Solution: Implement compaction algorithm (future improvement)

4. **Sequential allocation only**: Always allocates from start of available pool
   - Solution: Implement buddy allocator or best-fit strategy (future improvement)

5. **No block reuse optimization**: Freed blocks not optimized for reallocation
   - Solution: Implement free list coalescing (future improvement)

### Edge Cases Handled

| Edge Case | How It's Handled |
|-----------|------------------|
| Allocate 0 bytes | Raises `ValueError` (line 46) |
| Negative allocation | Raises `ValueError` (line 46) |
| Over-allocation | Raises `MemoryError` (line 49) |
| Double-free | Guard rail check at line 74-76 |
| Write to freed block | Raises `MemoryError` at line 19 |
| Read from freed block | Raises `MemoryError` at line 26 |
| Fake block creation | Raises `ValueError` at line 13 |
| Free unidentified block | Raises `ValueError` at line 61 |
| Write overflow | Raises `MemoryError` at line 21 |

## Alternatives considered
- Considered using Linked List to have an easier deletion from the allocated list. The trade-off would have been the space complexity, hence went with simple list implementation.

## Usage

### Installation

```bash
pip install -e ".[dev]"
```

### Setup

Create `.env`:
```
MEMORY_MANAGER_TOKEN = "your_secret_token"
```

### Example

```python
from memory_manager import MemoryManager

# Create manager with 100-byte buffer
mgr = MemoryManager(100)

# Allocate memory
block1 = mgr.alloc(20)
block2 = mgr.alloc(30)

# Write data
block1.write("hello")
print(block1.read())  # "hello"

# Free memory
mgr.free(block1)

# Can't write to freed block
block1.write("fail")  # ❌ MemoryError

# Reuse freed space
block3 = mgr.alloc(20)  # Reuses space from block1
```

### Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=memory_manager --cov-report=html

# Verbose
pytest -v
```

### Running Demo

```bash
python memory_manager.py
```

## Future Improvements

### High Priority (Quick Wins)

1. **Use `set` for `available_indices`** 
   - **Why**: O(1) membership checks instead of O(n)
   - **Impact**: 10-100x faster validation for large buffers
   - **Trade-off**: Lose ordering (acceptable for allocation)
   - **Implementation**: Change line 41 to `set(range(buffer_size))`, update slicing logic

2. **Add thread safety with `threading.Lock`**
   - **Why**: Enable concurrent access without corruption
   - **Impact**: Safe for multi-threaded environments
   - **Implementation**: Lock around alloc/free operations

3. **Add block statistics/debugging**
   - **Why**: Help users understand memory usage
   - **Impact**: Visibility into allocation patterns
   - **Implementation**: Add methods like `get_usage()`, `list_blocks()`

## Testing

- **Coverage**: 100% (excluding `__main__` demo)
- **Test Count**: 40+ test cases
- **Fixture Scope**: Function-scoped fixtures with session-wide env loading
- **Edge Cases**: All documented edge cases have corresponding tests

## Architecture Diagram

```
User Code
    ↓
MemoryManager (public API)
    ├─ alloc(size) → MemoryBlock
    ├─ free(block)
    └─ _add_memory_to_buffer()
           ↓
    MemoryBlock (sentinel-protected)
    ├─ write(data)
    ├─ read()
    └─ delete()
           ↓
    Internal State
    ├─ available_indices: list
    ├─ blocks: set (tracking)
    └─ buffer_indices per block
```

## Contributing

See `pyproject.toml` for dev dependencies. Run tests before submitting changes.

## License

MIT

## Disclosure

This ReadMe was generated using AI, after reading the project. I read through it and updated based on my preference.
