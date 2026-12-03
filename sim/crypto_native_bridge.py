"""
Python-Rust FFI Bridge for CyberAdapt Native Cryptography

This module provides Python bindings to the constant-time Rust cryptographic
primitives for ZK-TAT authentication. It uses ctypes to interface with the
compiled Rust shared library (cyberadapt_native.dll on Windows).

**Task 4.2**: Python wrapper module for FFI

**Features:**
- Constant-time ZK-TAT prove/verify operations
- Automatic fallback to pure Python if native library unavailable
- High-precision timing measurements
- Zero-copy serialization where possible

**Usage:**
    >>> from crypto_native_bridge import zktat_prove_native, zktat_verify_native
    >>> token, prove_time = zktat_prove_native(vehicle_id=123, context="telemetry")
    >>> is_valid, verify_time = zktat_verify_native(token, context="telemetry")
    >>> print(f"Valid: {is_valid}, Prove: {prove_time:.2f}µs, Verify: {verify_time:.2f}µs")
"""

import ctypes
import os
import sys
from pathlib import Path
from typing import Dict, Tuple, Optional

# ============================================================================
# Library Loading
# ============================================================================

_NATIVE_AVAILABLE = False
_NATIVE_LIB = None

def _load_native_library() -> Optional[ctypes.CDLL]:
    """
    Load the native Rust library.
    
    Search order:
    1. CYBERADAPT_NATIVE_LIB environment variable
    2. native/target/release/ (development)
    3. Same directory as this file (deployment)
    
    Returns:
        CDLL object if successful, None otherwise
    """
    global _NATIVE_AVAILABLE, _NATIVE_LIB
    
    # Determine library filename based on platform
    if sys.platform == "win32":
        lib_name = "cyberadapt_native.dll"
    elif sys.platform == "darwin":
        lib_name = "libcyberadapt_native.dylib"
    else:  # Linux and others
        lib_name = "libcyberadapt_native.so"
    
    # Search paths
    search_paths = []
    
    # 1. Environment variable
    if "CYBERADAPT_NATIVE_LIB" in os.environ:
        search_paths.append(Path(os.environ["CYBERADAPT_NATIVE_LIB"]))
    
    # 2. Development path (relative to this file)
    this_file = Path(__file__).resolve()
    sim_dir = this_file.parent
    project_root = sim_dir.parent
    native_release = project_root / "native" / "target" / "release" / lib_name
    search_paths.append(native_release)
    
    # 3. Same directory as this file (deployment)
    search_paths.append(sim_dir / lib_name)
    
    # Try loading
    for path in search_paths:
        if path.exists():
            try:
                lib = ctypes.CDLL(str(path))
                print(f"[crypto_native_bridge] Loaded native library from: {path}")
                _NATIVE_LIB = lib
                _NATIVE_AVAILABLE = True
                return lib
            except OSError as e:
                print(f"[crypto_native_bridge] Failed to load {path}: {e}")
                continue
    
    print(f"[crypto_native_bridge] Native library not found. Fallback to Python implementation.")
    return None

# Attempt to load library on module import
_NATIVE_LIB = _load_native_library()

# ============================================================================
# FFI Function Signatures
# ============================================================================

if _NATIVE_AVAILABLE and _NATIVE_LIB is not None:
    # zktat_prove_ffi signature
    # int32_t zktat_prove_ffi(
    #     const uint8_t* vid_bytes,
    #     usize vid_len,
    #     const uint8_t* context_bytes,
    #     usize context_len,
    #     uint8_t* token_out,
    #     double* prove_time_us_out
    # )
    _zktat_prove = _NATIVE_LIB.zktat_prove_ffi
    _zktat_prove.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # vid_bytes
        ctypes.c_size_t,                  # vid_len
        ctypes.POINTER(ctypes.c_uint8),  # context_bytes
        ctypes.c_size_t,                  # context_len
        ctypes.POINTER(ctypes.c_uint8),  # token_out
        ctypes.POINTER(ctypes.c_double),  # prove_time_us_out
    ]
    _zktat_prove.restype = ctypes.c_int32
    
    # zktat_verify_ffi signature
    # int32_t zktat_verify_ffi(
    #     const uint8_t* token_bytes,
    #     usize token_len,
    #     const uint8_t* context_bytes,
    #     usize context_len,
    #     int32_t* valid_out,
    #     double* verify_time_us_out
    # )
    _zktat_verify = _NATIVE_LIB.zktat_verify_ffi
    _zktat_verify.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # token_bytes
        ctypes.c_size_t,                  # token_len
        ctypes.POINTER(ctypes.c_uint8),  # context_bytes
        ctypes.c_size_t,                  # context_len
        ctypes.POINTER(ctypes.c_int32),  # valid_out
        ctypes.POINTER(ctypes.c_double),  # verify_time_us_out
    ]
    _zktat_verify.restype = ctypes.c_int32

    _zktat_prove_enrolled = _NATIVE_LIB.zktat_prove_enrolled_ffi
    _zktat_prove_enrolled.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # vid_bytes
        ctypes.c_size_t,                  # vid_len
        ctypes.POINTER(ctypes.c_uint8),  # rand_bytes
        ctypes.c_size_t,                  # rand_len
        ctypes.POINTER(ctypes.c_uint8),  # context_bytes
        ctypes.c_size_t,                  # context_len
        ctypes.POINTER(ctypes.c_uint8),  # token_out
        ctypes.POINTER(ctypes.c_double),  # prove_time_us_out
    ]
    _zktat_prove_enrolled.restype = ctypes.c_int32

    _rsu_cert_issue = _NATIVE_LIB.rsu_cert_issue_ffi
    _rsu_cert_issue.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # issuer_sk_bytes
        ctypes.POINTER(ctypes.c_uint8),  # commitment_bytes
        ctypes.POINTER(ctypes.c_uint8),  # validity_bytes
        ctypes.c_size_t,                  # validity_len
        ctypes.POINTER(ctypes.c_uint8),  # cert_out (64)
        ctypes.POINTER(ctypes.c_uint8),  # issuer_pk_out (32)
    ]
    _rsu_cert_issue.restype = ctypes.c_int32

    _rsu_cert_verify = _NATIVE_LIB.rsu_cert_verify_ffi
    _rsu_cert_verify.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # issuer_pk_bytes
        ctypes.POINTER(ctypes.c_uint8),  # commitment_bytes
        ctypes.POINTER(ctypes.c_uint8),  # validity_bytes
        ctypes.c_size_t,                  # validity_len
        ctypes.POINTER(ctypes.c_uint8),  # cert_bytes (64)
        ctypes.POINTER(ctypes.c_int32),  # valid_out
    ]
    _rsu_cert_verify.restype = ctypes.c_int32

    _r255_dh_keygen = _NATIVE_LIB.r255_dh_keygen_ffi
    _r255_dh_keygen.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # sk_out (32)
        ctypes.POINTER(ctypes.c_uint8),  # pk_out (32)
    ]
    _r255_dh_keygen.restype = ctypes.c_int32

    _r255_dh_agree = _NATIVE_LIB.r255_dh_agree_ffi
    _r255_dh_agree.argtypes = [
        ctypes.POINTER(ctypes.c_uint8),  # my_sk (32)
        ctypes.POINTER(ctypes.c_uint8),  # peer_pk (32)
        ctypes.POINTER(ctypes.c_uint8),  # epoch_ctx
        ctypes.c_size_t,                  # epoch_len
        ctypes.POINTER(ctypes.c_uint8),  # shared_key_out (32)
    ]
    _r255_dh_agree.restype = ctypes.c_int32

# ============================================================================
# High-Level Python API
# ============================================================================

def zktat_prove_native(vehicle_id: int, context: str) -> Tuple[Dict[str, bytes], float]:
    """
    Generate a ZK-TAT proof token using native constant-time Rust implementation.
    
    Args:
        vehicle_id: Integer vehicle ID (will be converted to 32-byte scalar)
        context: Context string for the proof (e.g., "telemetry-data")
    
    Returns:
        (token, prove_time_us) where:
            token: Dictionary with keys 'commitment', 'challenge', 's1', 's2' (all 32 bytes)
            prove_time_us: Proving time in microseconds
    
    Raises:
        RuntimeError: If native library is not available or FFI call fails
    """
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available. Use pure Python implementation or install library.")
    
    # Convert vehicle_id to 32-byte big-endian representation
    vid_bytes = vehicle_id.to_bytes(32, byteorder='big', signed=False)
    
    # Convert context to UTF-8 bytes
    context_bytes = context.encode('utf-8')
    
    # Prepare output buffers
    token_buffer = (ctypes.c_uint8 * 128)()
    prove_time = ctypes.c_double()
    
    # Call FFI function
    result = _zktat_prove(
        (ctypes.c_uint8 * 32).from_buffer_copy(vid_bytes),
        32,
        (ctypes.c_uint8 * len(context_bytes)).from_buffer_copy(context_bytes),
        len(context_bytes),
        token_buffer,
        ctypes.byref(prove_time)
    )
    
    if result != 0:
        raise RuntimeError(f"zktat_prove_ffi failed with code {result}")
    
    # Parse token from buffer
    token = {
        'commitment': bytes(token_buffer[0:32]),
        'challenge': bytes(token_buffer[32:64]),
        's1': bytes(token_buffer[64:96]),
        's2': bytes(token_buffer[96:128]),
    }
    
    return token, prove_time.value


def zktat_verify_native(token: Dict[str, bytes], context: str) -> Tuple[bool, float]:
    """
    Verify a ZK-TAT proof token using native constant-time Rust implementation.
    
    Args:
        token: Dictionary with keys 'commitment', 'challenge', 's1', 's2' (all 32 bytes)
        context: Context string for the verification (must match prove context)
    
    Returns:
        (is_valid, verify_time_us) where:
            is_valid: True if token is valid, False otherwise
            verify_time_us: Verification time in microseconds
    
    Raises:
        RuntimeError: If native library is not available or FFI call fails
        ValueError: If token format is invalid
    """
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available. Use pure Python implementation or install library.")
    
    # Validate token format
    required_keys = {'commitment', 'challenge', 's1', 's2'}
    if not all(k in token for k in required_keys):
        raise ValueError(f"Token must contain keys: {required_keys}")
    
    for key in required_keys:
        if len(token[key]) != 32:
            raise ValueError(f"Token field '{key}' must be 32 bytes, got {len(token[key])}")
    
    # Serialize token to buffer (128 bytes: 4 × 32)
    token_buffer = (ctypes.c_uint8 * 128)()
    token_buffer[0:32] = (ctypes.c_uint8 * 32).from_buffer_copy(token['commitment'])
    token_buffer[32:64] = (ctypes.c_uint8 * 32).from_buffer_copy(token['challenge'])
    token_buffer[64:96] = (ctypes.c_uint8 * 32).from_buffer_copy(token['s1'])
    token_buffer[96:128] = (ctypes.c_uint8 * 32).from_buffer_copy(token['s2'])
    
    # Convert context to UTF-8 bytes
    context_bytes = context.encode('utf-8')
    
    # Prepare output buffers
    is_valid = ctypes.c_int32()
    verify_time = ctypes.c_double()
    
    # Call FFI function
    result = _zktat_verify(
        token_buffer,
        128,
        (ctypes.c_uint8 * len(context_bytes)).from_buffer_copy(context_bytes),
        len(context_bytes),
        ctypes.byref(is_valid),
        ctypes.byref(verify_time)
    )
    
    if result != 0:
        raise RuntimeError(f"zktat_verify_ffi failed with code {result}")
    
    return bool(is_valid.value), verify_time.value


def zktat_prove_enrolled_native(
    vehicle_id: int, randomness_bytes: bytes, context: str
) -> Tuple[Dict[str, bytes], float]:
    """Prove ZK-TAT using an enrolled (vehicle_id, randomness) pair so C stays fixed across beacons."""
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available.")
    if len(randomness_bytes) != 32:
        raise ValueError("randomness_bytes must be 32 bytes")

    vid_bytes = vehicle_id.to_bytes(32, byteorder='big', signed=False)
    context_bytes = context.encode('utf-8')
    token_buffer = (ctypes.c_uint8 * 128)()
    prove_time = ctypes.c_double()

    result = _zktat_prove_enrolled(
        (ctypes.c_uint8 * 32).from_buffer_copy(vid_bytes),
        32,
        (ctypes.c_uint8 * 32).from_buffer_copy(randomness_bytes),
        32,
        (ctypes.c_uint8 * len(context_bytes)).from_buffer_copy(context_bytes),
        len(context_bytes),
        token_buffer,
        ctypes.byref(prove_time),
    )
    if result != 0:
        raise RuntimeError(f"zktat_prove_enrolled_ffi failed with code {result}")

    token = {
        'commitment': bytes(token_buffer[0:32]),
        'challenge': bytes(token_buffer[32:64]),
        's1': bytes(token_buffer[64:96]),
        's2': bytes(token_buffer[96:128]),
    }
    return token, prove_time.value


def rsu_cert_issue_native(
    issuer_sk_bytes: bytes, commitment_bytes: bytes, validity: str
) -> Tuple[bytes, bytes]:
    """Issue a 64-byte RSU Schnorr certificate over a commitment C and validity string. Returns (cert, issuer_pk)."""
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available.")
    if len(issuer_sk_bytes) != 32 or len(commitment_bytes) != 32:
        raise ValueError("issuer_sk_bytes and commitment_bytes must be 32 bytes")
    val_bytes = validity.encode('utf-8')
    cert_buf = (ctypes.c_uint8 * 64)()
    pk_buf = (ctypes.c_uint8 * 32)()
    result = _rsu_cert_issue(
        (ctypes.c_uint8 * 32).from_buffer_copy(issuer_sk_bytes),
        (ctypes.c_uint8 * 32).from_buffer_copy(commitment_bytes),
        (ctypes.c_uint8 * len(val_bytes)).from_buffer_copy(val_bytes),
        len(val_bytes),
        cert_buf,
        pk_buf,
    )
    if result != 0:
        raise RuntimeError(f"rsu_cert_issue_ffi failed with code {result}")
    return bytes(cert_buf), bytes(pk_buf)


def rsu_cert_verify_native(
    issuer_pk_bytes: bytes, commitment_bytes: bytes, validity: str, cert_bytes: bytes
) -> bool:
    """Verify a 64-byte RSU Schnorr certificate over a commitment C and validity string."""
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available.")
    if len(issuer_pk_bytes) != 32 or len(commitment_bytes) != 32 or len(cert_bytes) != 64:
        return False
    val_bytes = validity.encode('utf-8')
    valid_out = ctypes.c_int32()
    result = _rsu_cert_verify(
        (ctypes.c_uint8 * 32).from_buffer_copy(issuer_pk_bytes),
        (ctypes.c_uint8 * 32).from_buffer_copy(commitment_bytes),
        (ctypes.c_uint8 * len(val_bytes)).from_buffer_copy(val_bytes),
        len(val_bytes),
        (ctypes.c_uint8 * 64).from_buffer_copy(cert_bytes),
        ctypes.byref(valid_out),
    )
    return result == 0 and bool(valid_out.value)


def r255_dh_keygen_native() -> Tuple[bytes, bytes]:
    """Generate a Ristretto255 ECDH keypair `(sk_bytes, pk_bytes)` via native Rust FFI."""
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available.")
    sk_buf = (ctypes.c_uint8 * 32)()
    pk_buf = (ctypes.c_uint8 * 32)()
    result = _r255_dh_keygen(sk_buf, pk_buf)
    if result != 0:
        raise RuntimeError(f"r255_dh_keygen_ffi failed with code {result}")
    return bytes(sk_buf), bytes(pk_buf)


def r255_dh_agree_native(my_sk_bytes: bytes, peer_pk_bytes: bytes, epoch_ctx: str) -> bytes:
    """Derive a 32-byte domain-separated Ristretto255 ECDH shared secret for `epoch_ctx`."""
    if not _NATIVE_AVAILABLE or _NATIVE_LIB is None:
        raise RuntimeError("Native library not available.")
    if len(my_sk_bytes) != 32 or len(peer_pk_bytes) != 32:
        raise ValueError("my_sk_bytes and peer_pk_bytes must be 32 bytes")
    ctx_bytes = epoch_ctx.encode("utf-8")
    out_buf = (ctypes.c_uint8 * 32)()
    ctx_ptr = (ctypes.c_uint8 * len(ctx_bytes)).from_buffer_copy(ctx_bytes) if ctx_bytes else ctypes.cast(0, ctypes.POINTER(ctypes.c_uint8))
    result = _r255_dh_agree(
        (ctypes.c_uint8 * 32).from_buffer_copy(my_sk_bytes),
        (ctypes.c_uint8 * 32).from_buffer_copy(peer_pk_bytes),
        ctx_ptr,
        len(ctx_bytes),
        out_buf,
    )
    if result != 0:
        raise RuntimeError(f"r255_dh_agree_ffi failed with code {result}")
    return bytes(out_buf)


# ============================================================================
# Diagnostic Functions
# ============================================================================

def is_native_available() -> bool:
    """Check if native library is available."""
    return _NATIVE_AVAILABLE


def get_native_library_path() -> Optional[str]:
    """Get the path to the loaded native library."""
    if _NATIVE_LIB is not None:
        # Try to get library path (platform-dependent)
        if hasattr(_NATIVE_LIB, '_name'):
            return _NATIVE_LIB._name
    return None


def benchmark_native(iterations: int = 1000) -> Dict[str, float]:
    """
    Benchmark native cryptographic operations.
    
    Args:
        iterations: Number of iterations for benchmarking
    
    Returns:
        Dictionary with benchmark statistics:
            - prove_mean_us: Mean proving time in microseconds
            - prove_std_us: Standard deviation of proving time
            - verify_mean_us: Mean verification time in microseconds
            - verify_std_us: Standard deviation of verification time
    """
    if not _NATIVE_AVAILABLE:
        raise RuntimeError("Native library not available")
    
    import statistics
    
    prove_times = []
    verify_times = []
    
    # Warm-up
    for _ in range(10):
        vid = 12345
        token, _ = zktat_prove_native(vid, "benchmark")
        _, _ = zktat_verify_native(token, "benchmark")
    
    # Benchmark
    for i in range(iterations):
        vid = 1000 + i
        token, prove_time = zktat_prove_native(vid, "benchmark")
        is_valid, verify_time = zktat_verify_native(token, "benchmark")
        
        assert is_valid, "Token verification failed in benchmark"
        
        prove_times.append(prove_time)
        verify_times.append(verify_time)
    
    return {
        'prove_mean_us': statistics.mean(prove_times),
        'prove_std_us': statistics.stdev(prove_times),
        'prove_min_us': min(prove_times),
        'prove_max_us': max(prove_times),
        'verify_mean_us': statistics.mean(verify_times),
        'verify_std_us': statistics.stdev(verify_times),
        'verify_min_us': min(verify_times),
        'verify_max_us': max(verify_times),
    }


# ============================================================================
# Module Initialization
# ============================================================================

if __name__ == "__main__":
    print("CyberAdapt Native Cryptographic Bridge")
    print("=" * 50)
    print(f"Native library available: {is_native_available()}")
    
    if is_native_available():
        lib_path = get_native_library_path()
        print(f"Library path: {lib_path}")
        
        # Simple test
        print("\nRunning simple prove/verify test...")
        try:
            token, prove_time = zktat_prove_native(12345, "test-context")
            is_valid, verify_time = zktat_verify_native(token, "test-context")
            
            print(f"✅ Prove: {prove_time:.2f} µs")
            print(f"✅ Verify: {verify_time:.2f} µs")
            print(f"✅ Valid: {is_valid}")
            
            # Benchmark
            print("\nRunning benchmark (100 iterations)...")
            stats = benchmark_native(100)
            print(f"Prove: {stats['prove_mean_us']:.2f} ± {stats['prove_std_us']:.2f} µs")
            print(f"Verify: {stats['verify_mean_us']:.2f} ± {stats['verify_std_us']:.2f} µs")
            
        except Exception as e:
            print(f"❌ Error: {e}")
    else:
        print("❌ Native library not found. Please build it first:")
        print("   cd native && cargo build --release --lib")
