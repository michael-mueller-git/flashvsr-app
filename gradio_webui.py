"""
FlashVSR Gradio Web UI
======================

A web interface for FlashVSR video super-resolution with all CLI options exposed.

Usage:
    python gradio_webui.py
"""

import gradio as gr
import os
import sys
import torch
import gc
import traceback
import time
import cv2
import numpy as np
from typing import Optional, Tuple
from pathlib import Path

# =============================================================================
# Imports
# =============================================================================

try:
    from nodes import (
        init_pipeline, flashvsr, log,
        VAE_MODEL_OPTIONS, VAE_MODEL_MAP
    )
    from src.models import wan_video_dit
except ImportError as ex:
    print(ex)
    print("Error: Failed to import FlashVSR modules")
    print("Make sure you're running from the ComfyUI-FlashVSR_Stable directory")
    sys.exit(1)


# =============================================================================
# Gradio Web UI Implementation
# =============================================================================

class FlashVSRWebUI:
    """Gradio web UI for FlashVSR video super-resolution"""

    def __init__(self):
        self.pipe = None
        self.device = None
        self.dtype = None
        self.current_device = None

    def get_device_info(self) -> str:
        """Get information about available computation device"""
        if torch.cuda.is_available():
            device_count = torch.cuda.device_count()
            devices = []
            for i in range(device_count):
                props = torch.cuda.get_device_properties(i)
                devices.append(f"GPU {i}: {props.name} ({props.total_memory / 1024**3:.1f} GB)")
            return f"CUDA Available: Yes\n{chr(10).join(devices)}"
        elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
            return "MPS Available: Yes (Apple Silicon)"
        else:
            return "CUDA Not Available (Using CPU)"

    def get_model_info(self, model_type: str) -> Tuple[str, str]:
        """Get model information based on model type"""
        info = {
            'FlashVSR': 'Standard FlashVSR model for general use',
            'FlashVSR-v1.1': 'Recommended v1.1 model for better stability',
        }
        default_info = info.get(model_type, 'Standard model')
        return model_type, default_info

    def get_vae_info(self, vae_model: str) -> str:
        """Get VAE model information"""
        info = {
            'Wan2.1': 'Default VAE model (balanced quality/VRAM)',
            'Wan2.2': 'Latest Wan2.2 VAE model',
            'LightVAE_W2.1': '50%% less VRAM usage',
            'TAE_W2.2': 'Temporal Attention Encoder Wan2.2',
            'LightTAE_HY1.5': 'Lightweight Temporal Attention Encoder HY1.5',
        }
        return info.get(vae_model, f'VAE Model: {vae_model}')

    def init_pipeline_wrapper(
        self,
        model: str,
        mode: str,
        vae_model: str,
        device: str,
        precision: str
    ) -> Tuple[str, Optional[dict]]:
        """Initialize the FlashVSR pipeline"""
        try:
            # Initialize device
            if device == "auto":
                if torch.cuda.is_available():
                    self.device = "cuda:0"
                elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                    self.device = "mps"
                else:
                    self.device = "cpu"
            else:
                self.device = device

            # Set CUDA device
            if self.device.startswith("cuda"):
                torch.cuda.set_device(self.device)

            # Determine dtype
            if precision == "auto":
                if torch.cuda.is_available() and torch.cuda.is_bf16_supported():
                    self.dtype = torch.bfloat16
                else:
                    self.dtype = torch.float16
            elif precision == "bf16":
                self.dtype = torch.bfloat16
            else:
                self.dtype = torch.float16

            # Initialize pipeline
            print("init pipeline with", str(model), str(mode))
            self.pipe = init_pipeline(
                model=model,
                mode=mode,
                device=self.device,
                dtype=self.dtype,
                vae_model=vae_model
            )

            return "✓ Pipeline initialized successfully", None

        except Exception as e:
            error_msg = traceback.format_exc()
            print(error_msg)
            return f"✗ Error: {str(e)}", {"error": str(e)}

    def get_output_filename(self, input_path: str) -> Optional[str]:
        """Generate output filename with timestamp"""
        if not input_path:
            return None

        base_name = os.path.splitext(os.path.basename(input_path))[0]
        timestamp = int(time.time())
        output_name = f"{timestamp}_{base_name}.mp4"
        return os.path.join("/app/output", output_name)

    def get_output_files(self) -> list:
        """Get list of output files from /app/output directory"""
        output_dir = "/app/output"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
            return []

        files = []
        try:
            for filename in os.listdir(output_dir):
                filepath = os.path.join(output_dir, filename)
                if os.path.isfile(filepath):
                    files.append({
                        'name': filename,
                        'path': filepath,
                        'size': os.path.getsize(filepath),
                        'time': os.path.getmtime(filepath)
                    })
        except Exception:
            pass

        # Sort by time (newest first)
        files.sort(key=lambda x: x['time'], reverse=True)
        return files

    def process_video_wrapper(
        self,
        input_file: str,
        scale: int,
        vae_model: str,
        model: str,
        mode: str,
        device: str,
        precision: str,
        attention_mode: str,
        color_fix: bool,
        tiled_vae: bool,
        tiled_dit: bool,
        tile_size: int,
        tile_overlap: int,
        unload_dit: bool,
        sparse_ratio: float,
        kv_ratio: float,
        local_range: int,
        seed: int,
        frame_chunk_size: int,
        keep_models_on_cpu: bool,
        resize_factor: float,
        fps: float,
        codec: str,
        crf: int,
        start_frame: int,
        end_frame: int
    ) -> str:
        """Process video through FlashVSR pipeline"""
        if not input_file:
            return "✗ Error: Please provide input video"

        if self.pipe is None:
            return "✗ Error: Pipeline not initialized. Please initialize first."

        try:
            # Auto-generate output filename
            output_path = self.get_output_filename(input_file)

            if output_path is None:
                return "✗ Error: Failed to generate output path"

            if os.path.exists(output_path):
                return f"✗ Error: Output file '{output_path}' already exists."

            # Set attention mode
            wan_video_dit.ATTENTION_MODE = attention_mode

            # Read video
            import cv2
            import numpy as np

            if not os.path.exists(input_file):
                return f"✗ Error: Input file '{input_file}' not found"

            cap = cv2.VideoCapture(input_file)
            if not cap.isOpened():
                return f"✗ Error: Failed to open video '{input_file}'"

            input_fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()

            # Adjust end frame
            if end_frame == -1 or end_frame > total_frames:
                end_frame = total_frames

            frames_to_process = end_frame - start_frame
            last_h, last_w = 0, 0
            last_output_fps = fps if fps > 0 else input_fps
            frames_processed = 0
            w, h = 0, 0

            # Read frames in chunks if needed
            cap = cv2.VideoCapture(input_file)
            cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

            frames_list = []
            frame_idx = start_frame

            if frame_chunk_size == 0:
                # Process all frames at once - read all frames first
                while frame_idx < end_frame:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    frame_normalized = frame_rgb.astype(np.float32) / 255.0
                    frames_list.append(frame_normalized)
                    frame_idx += 1

                # Process all collected frames
                if not frames_list:
                    cap.release()
                    return "✗ Error: No frames to process"

                frames_tensor = torch.from_numpy(np.stack(frames_list, axis=0))

                # Process with FlashVSR
                output_frames = flashvsr(
                    pipe=self.pipe,
                    frames=frames_tensor,
                    scale=scale,
                    color_fix=color_fix,
                    tiled_vae=tiled_vae,
                    tiled_dit=tiled_dit,
                    tile_size=tile_size,
                    tile_overlap=tile_overlap,
                    unload_dit=unload_dit,
                    sparse_ratio=sparse_ratio,
                    kv_ratio=kv_ratio,
                    local_range=local_range,
                    seed=seed,
                    force_offload=keep_models_on_cpu,
                    enable_debug=True,
                    chunk_size=frame_chunk_size,
                    resize_factor=resize_factor,
                    mode=mode
                )

                # Get output dimensions
                h, w = output_frames.shape[1], output_frames.shape[2]
                output_fps = fps if fps > 0 else input_fps

                # Write output video directly (no intermediate storage)
                os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                out = cv2.VideoWriter(output_path, fourcc, output_fps, (w, h))

                if not out.isOpened():
                    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                    out = cv2.VideoWriter(output_path, fourcc, output_fps, (w, h))

                n_frames = output_frames.shape[0]
                for i in range(n_frames):
                    frame_np = np.clip(output_frames[i].cpu().numpy(), 0.0, 1.0)
                    frame_np = (frame_np * 255).astype(np.uint8)
                    frame_bgr = cv2.cvtColor(frame_np, cv2.COLOR_RGB2BGR)
                    out.write(frame_bgr)

                out.release()
                print(f"Processed all frames at once: {n_frames} frames")

                # Cleanup
                del frames_tensor, output_frames
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            else:
                # Process in chunks - read and process chunk by chunk
                last_h, last_w = 0, 0
                last_output_fps = fps if fps > 0 else input_fps
                frames_processed = 0
                video_writer = None

                print(f"Starting chunk processing with chunk size: {frame_chunk_size}")

                while frame_idx < end_frame:
                    current_chunk = []
                    for _ in range(frame_chunk_size):
                        if frame_idx >= end_frame:
                            break
                        ret, frame = cap.read()
                        if not ret:
                            break
                        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        frame_normalized = frame_rgb.astype(np.float32) / 255.0
                        current_chunk.append(frame_normalized)
                        frame_idx += 1

                    if current_chunk:
                        print(f"Processing chunk: frames {frame_idx - len(current_chunk) + 1} to {frame_idx} | Remaining: {end_frame - frame_idx}")

                        # Process current chunk
                        chunk_tensor = torch.from_numpy(np.stack(current_chunk, axis=0))

                        # Process with FlashVSR
                        output_frames = flashvsr(
                            pipe=self.pipe,
                            frames=chunk_tensor,
                            scale=scale,
                            color_fix=color_fix,
                            tiled_vae=tiled_vae,
                            tiled_dit=tiled_dit,
                            tile_size=tile_size,
                            tile_overlap=tile_overlap,
                            unload_dit=unload_dit,
                            sparse_ratio=sparse_ratio,
                            kv_ratio=kv_ratio,
                            local_range=local_range,
                            seed=seed,
                            force_offload=keep_models_on_cpu,
                            enable_debug=True,
                            chunk_size=frame_chunk_size,
                            resize_factor=resize_factor,
                            mode=mode
                        )

                        # Get output dimensions - need to set video writer
                        h, w = output_frames.shape[1], output_frames.shape[2]
                        last_h, last_w = h, w
                        last_output_fps = fps if fps > 0 else input_fps
                        frames_processed += len(current_chunk)

                        # Initialize video writer if first chunk or dimensions changed
                        if video_writer is None:
                            print(f"Initializing video writer with dimensions: {w}x{h} at {last_output_fps} FPS")

                            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

                            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                            video_writer = cv2.VideoWriter(output_path, fourcc, last_output_fps, (w, h))

                            if not video_writer.isOpened():
                                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                                video_writer = cv2.VideoWriter(output_path, fourcc, last_output_fps, (w, h))

                            if not video_writer.isOpened():
                                if video_writer is not None:
                                    video_writer.release()
                                return f"✗ Error: Failed to initialize video writer for output path: {output_path}"

                        # Write each frame immediately to video file (without keeping in RAM)
                        n_frames = output_frames.shape[0]
                        for i in range(n_frames):
                            frame_np = np.clip(output_frames[i].cpu().numpy(), 0.0, 1.0)
                            frame_np = (frame_np * 255).astype(np.uint8)
                            frame_bgr = cv2.cvtColor(frame_np, cv2.COLOR_RGB2BGR)
                            video_writer.write(frame_bgr)

                        # Cleanup chunk memory
                        del chunk_tensor, output_frames
                        gc.collect()
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                    else:
                        print(f"No more frames to process. Reached: {frame_idx}, Target: {end_frame}")
                        break

                # Release video writer
                if video_writer is not None:
                    video_writer.release()
                    print(f"Video writing complete: {frames_processed} frames written")
                else:
                    return f"✗ Error: No frames were processed"

            result = f"✓ Video processing complete!\n"
            result += f"Input: {input_file}\n"
            result += f"Output: {output_path}\n"
            result += f"Frames: {frames_processed} processed\n"
            result += f"Resolution: {last_w}x{last_h}\n"
            result += f"Output FPS: {last_output_fps:.2f}\n"

            return result

        except Exception as e:
            import traceback
            error_msg = f"✗ Error during processing:\n{str(e)}\n\n{traceback.format_exc()}"
            return error_msg

    def cleanup(self):
        """Cleanup resources"""
        if self.pipe is not None:
            del self.pipe
            self.pipe = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


# =============================================================================
# Gradio Interface Setup
# =============================================================================

def create_gradio_interface():
    """Create and configure the Gradio interface"""

    webui = FlashVSRWebUI()

    with gr.Blocks(title="FlashVSR - Video Super Resolution") as demo:

        gr.Markdown("""
        # FlashVSR - Video Super Resolution
        **High-performance Video Super Resolution with VRAM optimization**
        """)

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 📤 Input Video")
                input_file = gr.File(
                    label="Input Video",
                    file_types=[".mp4", ".avi", ".mov", ".mkv"]
                )

                gr.Markdown("### 📥 Output Video")
                gr.Textbox(
                    label="Output Path (Auto-generated)",
                    value="Generated automatically based on input filename",
                    interactive=False
                )

            with gr.Column(scale=1):
                gr.Markdown("### ⚙️ Processing Settings")

                scale = gr.Slider(
                    label="Upscale Factor",
                    minimum=2,
                    maximum=4,
                    value=2,
                    step=1,
                    info="2x or 4x upscale"
                )

                mode = gr.Radio(
                    label="Operation Mode",
                    choices=['tiny', 'tiny-long', 'full'],
                    value='full',
                    info='tiny: faster, standard memory | tiny-long: optimized for long videos | full: higher quality, max VRAM'
                )

                vae_model = gr.Dropdown(
                    label="VAE Model",
                    choices=VAE_MODEL_OPTIONS,
                    value='Wan2.1',
                    info='Auto-downloads if missing'
                )

        with gr.Accordion("🔧 Advanced Settings", open=False):
            with gr.Row():
                model = gr.Radio(
                    label="Model Version",
                    choices=['FlashVSR', 'FlashVSR-v1.1'],
                    value='FlashVSR-v1.1'
                )
                attention_mode = gr.Dropdown(
                    label="Attention Mode",
                    choices=['sparse_sage_attention', 'block_sparse_attention', 'flash_attention_2', 'sdpa'],
                    value='sparse_sage_attention'
                )
                precision = gr.Radio(
                    label="Precision",
                    choices=['fp16', 'bf16', 'auto'],
                    value='auto'
                )

            device = gr.Radio(
                label="Computation Device",
                choices=['auto', 'cuda:0', 'cuda:1', 'cpu'],
                value='auto'
            )

            color_fix = gr.Checkbox(
                label="Apply Color Correction",
                value=True
            )

            tiled_vae = gr.Checkbox(
                label="Enable VAE Tiling",
                value=False
            )

            tiled_dit = gr.Checkbox(
                label="Enable DiT Tiling",
                value=False
            )

            tile_size = gr.Slider(
                label="Tile Size",
                minimum=32,
                maximum=1024,
                value=512,
                step=32,
                info="Smaller = less VRAM, more tiles, slower"
            )

            tile_overlap = gr.Slider(
                label="Tile Overlap",
                minimum=8,
                maximum=512,
                value=24,
                step=8,
                info="Higher = smoother transitions"
            )

            unload_dit = gr.Checkbox(
                label="Unload DiT Before VAE Decode",
                value=False
            )

            sparse_ratio = gr.Slider(
                label="Sparse Ratio",
                minimum=1.5,
                maximum=2.0,
                value=2.0,
                step=0.1
            )

            kv_ratio = gr.Slider(
                label="KV Cache Ratio",
                minimum=1.0,
                maximum=3.0,
                value=3.0,
                step=0.1
            )

            local_range = gr.Radio(
                label="Local Attention Range",
                choices=[9, 11],
                value=11
            )

            seed = gr.Number(
                label="Random Seed",
                value=0,
                precision=0
            )

            frame_chunk_size = gr.Number(
                label="Frame Chunk Size",
                value=0,
                precision=0,
                info="0 = process all frames at once"
            )

            keep_models_on_cpu = gr.Checkbox(
                label="Keep Models on CPU RAM",
                value=True
            )

            resize_factor = gr.Slider(
                label="Resize Factor",
                minimum=0.1,
                maximum=1.0,
                value=1.0,
                step=0.1
            )

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 🎬 Output Settings")
                fps = gr.Number(
                    label="Output FPS",
                    value=0,
                    precision=2,
                    info="0 = use input FPS"
                )

                codec = gr.Dropdown(
                    label="Video Codec",
                    choices=['libx264', 'libx265', 'h264_nvenc'],
                    value='libx265'
                )

                crf = gr.Slider(
                    label="Quality (CRF)",
                    minimum=0,
                    maximum=51,
                    value=17,
                    step=1
                )

            with gr.Column(scale=1):
                start_frame = gr.Number(
                    label="Start Frame",
                    value=0,
                    precision=0
                )

                end_frame = gr.Number(
                    label="End Frame",
                    value=-1,
                    precision=0,
                    info="-1 = process all frames"
                )

        gr.Markdown("""
        ---
        **Instructions:**
        1. Upload or select input video
        2. Enter output file path
        3. Adjust processing settings (optional)
        4. Click "Process Video"
        """)

        with gr.Row():
            init_btn = gr.Button(
                "🚀 Initialize Pipeline",
                variant="primary",
                size="lg"
            )

            process_btn = gr.Button(
                "▶️ Process Video",
                variant="primary",
                size="lg"
            )

            cleanup_btn = gr.Button(
                "🧹 Cleanup",
                variant="secondary"
            )

        with gr.Row():
            status_output = gr.Textbox(
                label="Status",
                interactive=False,
                lines=8
            )

        with gr.Accordion("📁 Output Files", open=True):
            output_videos = gr.File(
                value=[],
                label="Videos",
                visible=True
            )

            def update_file_list():
                files = webui.get_output_files()
                output_files = [f['path'] for f in files]
                return output_files


            timer1 = gr.Timer(4, active=True)
            timer1.tick(update_file_list, outputs=output_videos)

        device_info = gr.Textbox(
            label="Device Info",
            interactive=False,
            value=webui.get_device_info()
        )

        model_info = gr.Textbox(
            label="Model Info",
            interactive=False,
            value="FlashVSR-v1.1 | Wan2.1 | Standard model"
        )

        # Initialize pipeline on first load
        def on_load():
            return webui.get_device_info()

        demo.load(on_load, None, device_info)

        # Event handlers
        def on_model_change(model, vae_model):
            return f"{model} | {vae_model} | Standard model"

        model.change(
            lambda m, v: f"{m} | {vae_model} | {webui.get_model_info(m)[1]}",
            inputs=[model, vae_model],
            outputs=model_info
        )

        vae_model.change(
            lambda m, v: f"{model} | {v} | {webui.get_vae_info(v)}",
            inputs=[model, vae_model],
            outputs=model_info
        )

        init_btn.click(
            fn=webui.init_pipeline_wrapper,
            inputs=[
                model,
                mode,
                vae_model,
                device,
                precision
            ],
            outputs=status_output
        )

        process_btn.click(
            fn=webui.process_video_wrapper,
            inputs=[
                input_file,
                scale,
                vae_model,
                model,
                mode,
                device,
                precision,
                attention_mode,
                color_fix,
                tiled_vae,
                tiled_dit,
                tile_size,
                tile_overlap,
                unload_dit,
                sparse_ratio,
                kv_ratio,
                local_range,
                seed,
                frame_chunk_size,
                keep_models_on_cpu,
                resize_factor,
                fps,
                codec,
                crf,
                start_frame,
                end_frame
            ],
            outputs=status_output
        )

        cleanup_btn.click(
            fn=lambda: (
                webui.cleanup(),
                "✓ Cleanup complete",
            ),
            outputs=[status_output]
        )

    return demo


# =============================================================================
# Main entry point
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("FlashVSR Gradio Web UI")
    print("=" * 60)
    print("\nStarting server...")

    demo = create_gradio_interface()

    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True
    )
