# AGENTS.md - ComfyUI-FlashVSR_Stable Development Guidelines

## Build, Lint, and Test Commands

### Running Tests

**Run all tests:**
```bash
python -m pytest test_mock.py -v
```

**Run single test:**
```bash
python -m pytest test_mock.py::TestFlashVSRNodes::test_nodes_import -v
```

**Run with coverage:**
```bash
python -m pytest test_mock.py -v --cov=. --cov-report=html
```

### Installation

**Install dependencies:**
```bash
pip install -r requirements.txt
```

**Install development dependencies (if added):**
```bash
pip install -e ".[dev]"
```

### Project Structure

```
ComfyUI-FlashVSR_Stable/
├── src/                          # Source code
│   ├── configs/                  # Configuration files
│   ├── models/                   # PyTorch models
│   ├── pipelines/                # Processing pipelines
│   ├── schedulers/               # Scheduling logic
│   └── vram_management/          # Memory management
├── cli_main.py                   # Command-line interface
├── nodes.py                      # ComfyUI node definitions
├── test_mock.py                  # Test suite
├── requirements.txt              # Python dependencies
├── pyproject.toml                # Project configuration
└── workflow/                     # Sample workflows
```

## Code Style Guidelines

### Import Organization

**Standard order:**
1. Python standard library imports
2. Third-party library imports
3. Local module imports (with try/except for relative imports)

**Example:**
```python
import torch
import torch.nn as nn
import numpy as np
from einops import rearrange
from typing import Tuple, Optional, List

try:
    from .src.models import WanModel
except ImportError:
    from src.models import WanModel
```

### File Structure

**Module organization:**
- Single Responsibility: Each file should handle one major component
- Type hints in function signatures: `def function(param: Type) -> ReturnType:`
- Section comments for logical groupings: `# ============ Section Name ============`

**File size preference:**
- Keep files under 500 lines when possible
- For complex models, split into logical sections with comments
- Use `# -----------------------------` style separators

### Code Formatting

**Indentation:**
- 4 spaces (no tabs)
- Consistent indentation throughout

**Line length:**
- Maximum 120 characters (common in AI/ML projects)
- Break long lines at operators or after commas

**Docstrings:**
- Use triple-quoted strings for module docstrings
- Include one-line summary followed by description
- Include usage examples for CLI functions
- Type hints in function parameters and returns

**Example:**
```python
"""
Module docstring here.

Example:
    >>> example_function(1, 2)
    3
"""
```

### Naming Conventions

**Functions and variables:**
- snake_case: `def calculate_vram_usage():`, `vram_available`

**Classes:**
- PascalCase: `class WanVideoVAE:`, `class FlashVSRTinyPipeline`

**Constants:**
- UPPER_CASE: `VAE_FULL_DIM`, `CACHE_T`

**Private members:**
- Leading underscore: `_internal_function()`, `_calc_mean_std()`

### Type Hints

**Function definitions:**
```python
def process_video(
    input_path: str,
    output_path: str,
    scale: int = 2,
    device: str = "cuda:0"
) -> Optional[str]:
```

**Class attributes:**
```python
class WanModel(torch.nn.Module):
    def __init__(self, dim: int = 1024):
        self.dim: int = dim
        self.num_heads: int = 16
```

### Error Handling

**Import error handling:**
```python
try:
    from sageattention import sageattn
    SAGE_ATTN_AVAILABLE = True
except ModuleNotFoundError:
    SAGE_ATTN_AVAILABLE = False
```

**File operations:**
```python
if not os.path.exists(video_path):
    raise FileNotFoundError(f"Input video not found: {video_path}")

try:
    frames = load_video(video_path)
except Exception as e:
    raise RuntimeError(f"Failed to load video {video_path}: {e}")
```

**Type checking:**
```python
assert feat.dim() == 4, 'feat 必须是 (N, C, H, W)'
```

### Code Comments

**Module-level:**
- One-line summary at top
- Purpose statement
- Usage examples for CLI

**Function-level:**
- Brief description
- Parameter explanations
- Return value documentation
- Edge cases if relevant

**Section comments:**
- Use `# ============` or `# -----------------------------` style
- Mark major code blocks

**Inline comments:**
- Explain complex logic
- Document non-obvious calculations
- Use for TODO/FIXME notes
```python
# TODO: Optimize memory usage for long videos
# FIX: This workaround prevents float overflow in certain edge cases
```

### PyTorch Best Practices

**Device management:**
```python
device = torch.device("cuda:0") if torch.cuda.is_available() else torch.device("cpu")

# Move tensors to device
tensor = tensor.to(device)

# Keep models on CPU when not in use
if not torch.cuda.is_available() or keep_on_cpu:
    model.to("cpu")
```

**Gradient management:**
```python
@torch.no_grad()
def inference_only_function(input_data):
    # No gradients needed for inference
    pass
```

**Type management:**
```python
dtype = torch.float16
model = model.to(dtype=dtype)
```

### Testing Guidelines

**Test structure:**
- Use `unittest.TestCase` for test classes
- Mock external dependencies
- Test edge cases and error conditions
- Keep tests isolated

**Example:**
```python
class TestFlashVSRNodes(unittest.TestCase):
    def test_nodes_import(self):
        self.assertTrue(hasattr(FlashVSRNode, 'INPUT_TYPES'))
```

### CLI Development

**Argument parsing:**
- Map CLI arguments 1:1 to ComfyUI node parameters
- Provide comprehensive help text
- Include usage examples in epilog
- Use descriptive argument names

**Error messages:**
- Clear and actionable
- Include relevant context
- Use `f-strings` for formatting

### Performance Considerations

**Memory management:**
- Use `torch.cuda.empty_cache()` when appropriate
- Track VRAM usage with `torch.cuda.mem_get_info()`
- Implement progressive fallback for OOM conditions

**Device placement:**
- Explicit device placement for all tensors
- Clean up GPU resources after operations
- Keep frequently-used models on GPU

### Code Quality Checklist

- [ ] All imports are ordered correctly
- [ ] Function signatures include type hints
- [ ] Docstrings follow project style
- [ ] Error handling covers expected cases
- [ ] No unused variables or imports
- [ ] Tests cover main functionality
- [ ] Code follows naming conventions
- [ ] PyTorch operations use proper device/dtype
- [ ] No TODO/FIXME notes without action plans
- [ ] Comments explain complex logic

### Additional Notes

**Language:**
- Code comments in English
- Chinese comments acceptable for algorithmic details (found in pipeline files)

**VRAM Optimization:**
- Always check available resources before processing
- Provide fallback options for insufficient VRAM
- Document recommended settings for different GPU sizes

**Model Loading:**
- Use state dict hashing for automatic model detection
- Support multiple model formats (safetensors, bin, ckpt, pth)
- Implement automatic model downloading from HuggingFace
