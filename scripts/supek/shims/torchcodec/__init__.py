# Shim that hides the container's torchcodec from Python on Supek.
#
# The vllm-0.32.0-cu129 image ships torchcodec 0.17.0 built against CUDA 13 (it links
# libnvrtc.so.13 and libcudart.so.13), while torch in the image is cu129 and the Supek
# driver (565) only supports CUDA 12.7. Importing torchcodec therefore raises OSError,
# which vLLM does not catch (it only catches ImportError/RuntimeError), so even
# `from vllm import LLM` crashes. We only use text, never audio or video, so making the
# import fail with ImportError lets vLLM fall back cleanly.
#
# Used via: apptainer exec --nv --env PYTHONPATH=<repo>/scripts/supek/shims ...
raise ImportError("torchcodec disabled on Supek: CUDA 13 build in a cu129 image")
