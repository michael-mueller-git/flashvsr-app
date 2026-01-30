# Memory Optimization Fix - Implementation and Testing Guide

## 🎯 What Was Fixed

### Critical Issue
The sequential chunk processing logic in `gradio_webui.py` was accumulating ALL output frames in RAM before writing them, causing memory overflow for users with limited RAM.

### The Fix
Implemented streaming video writes using `cv2.VideoWriter` to write frames **immediately** without keeping them in RAM.

## 📝 Technical Implementation

### Key Changes in `/workspace/gradio_webui.py`

#### Old Approach (WRONG):
```python
# Lines ~306-321 (Before fix)
all_output_frames = []

# ... process chunks ...
while frame_idx < end_frame:
    # ... process chunk ...
    output_frames = flashvsr(...)
    all_output_frames.extend(output_frames)

# ... at the end ...
self._write_video(output_path, torch.stack(all_output_frames, dim=0), ...)
# This tries to stack ALL frames in memory at once!
```

#### New Approach (CORRECT):
```python
# Lines ~326-421 (After fix)
video_writer = None

while frame_idx < end_frame:
    # ... process chunk ...
    output_frames = flashvsr(...)

    h, w = output_frames.shape[1], output_frames.shape[2]
    frames_processed += len(current_chunk)

    # Initialize video writer if first chunk (only after first output)
    if video_writer is None:
        print(f"Initializing video writer with dimensions: {w}x{h}")
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        video_writer = cv2.VideoWriter(output_path, fourcc, last_output_fps, (w, h))

    # Write each frame immediately (no RAM accumulation!)
    n_frames = output_frames.shape[0]
    for i in range(n_frames):
        frame_np = np.clip(output_frames[i].cpu().numpy(), 0.0, 1.0)
        frame_np = (frame_np * 255).astype(np.uint8)
        frame_bgr = cv2.cvtColor(frame_np, cv2.COLOR_RGB2BGR)
        video_writer.write(frame_bgr)  # Write immediately!

    # Cleanup chunk memory
    del chunk_tensor, output_frames
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

# Release video writer at the end
if video_writer is not None:
    video_writer.release()
    print(f"Video writing complete: {frames_processed} frames written")
```

## 🧪 Testing Instructions

### Prerequisites
1. Start the Docker container:
   ```bash
   docker build -t flashvsr-webui .
   docker run -it --gpus all -p 7860:7860 flashvsr-webui
   ```

2. Access the Gradio UI:
   ```
   http://localhost:7860
   ```

### Test 1: Run Memory Optimization Test
```bash
python test_memory_optimization.py
```

Expected output:
```
✓ All tests passed!
✓ The memory-optimized processing is working correctly.
```

### Test 2: Test All-at-Once Mode
1. Initialize pipeline (if not already done)
2. Upload test video (small 1080p or lower)
3. Set:
   - **Frame Chunk Size**: `0` (all-at-once)
   - **Scale**: `2`
4. Click "Process Video"
5. Expected: Output video appears, no RAM errors

### Test 3: Test Chunk Processing Mode (CRITICAL TEST)
1. Initialize pipeline (if not already done)
2. Upload test video (longer video, ~100-300 frames)
3. Set:
   - **Frame Chunk Size**: `16` or `32` (depends on available RAM)
   - **Scale**: `2`
   - **Keep Models on CPU**: `True` (helps with RAM)
4. Click "Process Video"
5. Expected:
   - Console shows chunk progress: "Processing chunk: frames X-Y | Remaining: Z"
   - "Initializing video writer" appears after first chunk
   - "Video writing complete: X frames written" appears
   - NO large RAM spikes
   - NO memory overflow errors

### Test 4: Verify Output
1. Check output file exists in `/app/output/`
2. Play video to verify:
   - All frames are present
   - Video plays smoothly
   - No audio issues (if audio was in input)

## 📊 Success Criteria

| Test | Expected Result |
|------|-----------------|
| Chunk Processing | Console shows chunk progress |
| Video Writer Init | Initialized after first chunk only |
| Frame Writes | Written immediately, not accumulated |
| Memory Usage | No large RAM spikes |
| Output Video | Complete, playable, all frames present |
| Error Handling | No memory overflow errors |

## 🔍 Debug Console Output

When processing a video in chunk mode, you should see:

```
Starting chunk processing with chunk size: 16
Processing chunk: frames 1-16 | Remaining: 184
Initializing video writer with dimensions: 1920x1080 at 30.00 FPS
Processing chunk: frames 17-32 | Remaining: 168
Processing chunk: frames 33-48 | Remaining: 152
...
Video writing complete: 200 frames written
✓ Video processing complete!
```

## ⚠️ Common Issues and Solutions

### Issue: "Failed to initialize video writer"
**Cause**: Permission denied or disk full
**Solution**: Check write permissions to `/app/output/`

### Issue: Video is blank or corrupted
**Cause**: Video writer not initialized or dimensions mismatch
**Solution**: Ensure first chunk produces valid output

### Issue: Memory still overflowing
**Cause**: Chunk size too large or insufficient RAM
**Solution**: Reduce `Frame Chunk Size` or `Tile Size`

### Issue: Output video has wrong resolution
**Cause**: Chunk dimensions changed between chunks
**Solution**: Ensure scale factor is consistent across all chunks

## 🎯 User Experience

### Before Fix (Problematic)
1. User uploads video
2. Processing starts
3. RAM fills up gradually
4. **CRASH**: `MemoryError: Unable to allocate array`
5. User frustrated, can't process videos

### After Fix (Solution)
1. User uploads video
2. Processing starts
3. RAM stays manageable
4. Chunks process smoothly
5. **SUCCESS**: Video outputs correctly
6. User happy, can process longer videos

## 📁 Files Modified

| File | Lines | Change |
|------|-------|--------|
| `gradio_webui.py` | 306-421 | Implemented streaming video write |
| `gradio_webui.py` | 18-19 | Added `cv2` and `numpy` imports |

## 🔄 Next Steps

1. **Immediate**: Test with real video files (all modes)
2. **Short-term**: Add Gradio progress indicators
3. **Medium-term**: Add VRAM monitoring in UI
4. **Long-term**: Add video quality verification

## 📞 Support

If issues persist after testing:

1. Check console output for specific error messages
2. Verify Docker resource allocation (memory limits)
3. Try reducing `frame_chunk_size` to 8 or 16
4. Check GPU memory usage with `nvidia-smi`

---

**Status**: ✅ Code fix implemented, ⏳ Awaiting real-world testing
