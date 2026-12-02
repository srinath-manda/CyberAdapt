"""
CyberAdapt: Enhanced Cryptographic Core with Backend Selection

**Task 5**: Backend selection wrapper for crypto_gate.py

This module extends crypto_gate.py with:
- Backend selection: "auto", "native", "python"  
- Constant-time Rust implementation (native backend)
- Automatic fallback to pure Python
- Deprecation warnings for variable-time operations

Usage:
    from crypto_gate_enhanced import ZKTATEnhanced, CyberAdaptCryptoEngineEnhanced
    
    # Auto backend (prefers native)
    token = ZKTATEnhanced.prove(vid=123, context="data", backend="auto")
    is_valid = ZKTATEnhanced.verify(token, "data", backend="auto")
    
    # Force Python backend
    token = ZKTATEnhanced.prove(vid=123, context="data", backend="python")
"""

import warnings
from typing import Dict, Literal, Tuple, Optional

# Import original crypto_gate for Python fallback
from crypto_gate import (
    ZKTAT as ZKTAT_Python,
    CyberAdaptCryptoEngine,
    RevocationBloomFilter,
    HPO,
    SMBP_TABLE_G,
    SMBP_TABLE_H,
)

# Try to import native backend
try:
    from crypto_native_bridge import (
        zktat_prove_native,
        zktat_verify_native,
        is_native_available,
    )
    _NATIVE_AVAILABLE = is_native_available()
except ImportError:
    _NATIVE_AVAILABLE = False
    zktat_prove_native = None
    zktat_verify_native = None

BackendType = Literal["auto", "native", "python"]


class ZKTATEnhanced:
    """
    Enhanced ZK-TAT with backend selection.
    
    Backends:
    - "auto": Prefer native (constant-time Rust), fallback to Python
    - "native": Force constant-time Rust implementation  
    - "python": Force pure Python implementation (variable-time SMBP)
    """
    
    @staticmethod
    def prove(vid: int, context: str, backend: BackendType = "auto", smbp: bool = True) -> Tuple[Dict, Optional[float]]:
        """
        Generate ZK-TAT proof token.
        
        Args:
            vid: Vehicle ID scalar
            context: Context string (e.g., "telemetry-data")
            backend: "auto", "native", or "python"
            smbp: Use SMBP precomputation (Python backend only)
        
        Returns:
            (token_dict, timing_us) where timing is None for Python backend
        
        Raises:
            ValueError: If "native" backend requested but unavailable
            RuntimeError: If native prove operation fails
        """
        # Backend selection logic
        use_native = False
        
        if backend == "auto":
            use_native = _NATIVE_AVAILABLE
            if not use_native:
                warnings.warn(
                    "Native backend unavailable, using Python fallback. "
                    "Build native library for constant-time operations: "
                    "cd native && cargo build --release",
                    RuntimeWarning,
                    stacklevel=2
                )
        elif backend == "native":
            if not _NATIVE_AVAILABLE:
                raise ValueError(
                    "Native backend explicitly requested but not available. "
                    "Build it with: cd native && cargo build --release"
                )
            use_native = True
        elif backend == "python":
            use_native = False
            if smbp:
                warnings.warn(
                    "Using Python backend with variable-time SMBP. "
                    "Consider using backend='auto' or 'native' for constant-time operations.",
                    DeprecationWarning,
                    stacklevel=2
                )
        else:
            raise ValueError(f"Invalid backend: {backend}. Must be 'auto', 'native', or 'python'")
        
        # Execute prove operation
        if use_native:
            # Native Rust implementation (constant-time)
            token_native, prove_time_us = zktat_prove_native(vid, context)
            
            # Convert native token format to Python dict for compatibility
            token = {
                'commitment_bytes': token_native['commitment'],
                'challenge_bytes': token_native['challenge'],
                's1_bytes': token_native['s1'],
                's2_bytes': token_native['s2'],
                'context': context,
                'backend': 'native',
            }
            return token, prove_time_us
        else:
            # Python fallback
            token = ZKTAT_Python.prove(vid, context, smbp=smbp)
            token['backend'] = 'python'
            return token, None
    
    @staticmethod
    def verify(token: Dict, expected_context: str, backend: BackendType = "auto", smbp: bool = True) -> Tuple[bool, Optional[float]]:
        """
        Verify ZK-TAT proof token.
        
        Args:
            token: Token dictionary (from prove())
            expected_context: Expected context string
            backend: "auto", "native", or "python"
            smbp: Use SMBP precomputation (Python backend only)
        
        Returns:
            (is_valid, timing_us) where timing is None for Python backend
        
        Raises:
            ValueError: If "native" backend requested but unavailable
            RuntimeError: If native verify operation fails
        """
        # Check which backend was used for proving
        token_backend = token.get('backend', 'python')
        
        # Backend selection
        use_native = False
        
        if backend == "auto":
            # Prefer same backend as proof if possible
            if token_backend == 'native' and _NATIVE_AVAILABLE:
                use_native = True
            elif token_backend == 'python':
                use_native = False
            else:
                # Token is native but native unavailable - error
                raise RuntimeError(
                    "Token was generated with native backend but native library unavailable for verification"
                )
        elif backend == "native":
            if not _NATIVE_AVAILABLE:
                raise ValueError("Native backend explicitly requested but not available")
            if token_backend != 'native':
                raise ValueError("Cannot verify Python token with native backend (incompatible formats)")
            use_native = True
        elif backend == "python":
            if token_backend == 'native':
                raise ValueError("Cannot verify native token with Python backend (incompatible formats)")
            use_native = False
        else:
            raise ValueError(f"Invalid backend: {backend}")
        
        # Execute verify operation
        if use_native:
            # Native Rust verification
            token_native = {
                'commitment': token['commitment_bytes'],
                'challenge': token['challenge_bytes'],
                's1': token['s1_bytes'],
                's2': token['s2_bytes'],
            }
            is_valid, verify_time_us = zktat_verify_native(token_native, expected_context)
            return is_valid, verify_time_us
        else:
            # Python verification
            is_valid = ZKTAT_Python.verify(token, expected_context, smbp=smbp)
            return is_valid, None
    
    @staticmethod
    def is_native_available() -> bool:
        """Check if native backend is available."""
        return _NATIVE_AVAILABLE


class CyberAdaptCryptoEngineEnhanced(CyberAdaptCryptoEngine):
    """
    Enhanced CyberAdaptCryptoEngine with configurable backend.
    
    Extends the original engine with backend selection while maintaining
    backward compatibility.
    """
    
    def __init__(self, crypto_backend: BackendType = "auto"):
        """
        Initialize crypto engine with backend selection.
        
        Args:
            crypto_backend: "auto", "native", or "python"
        """
        super().__init__()
        self.crypto_backend = crypto_backend
        
        if crypto_backend == "auto" and not _NATIVE_AVAILABLE:
            warnings.warn(
                "Native backend unavailable, crypto engine using Python fallback",
                RuntimeWarning
            )
    
    def generate_zktat_token(self, vid: int, context: str) -> Tuple[Dict, Optional[float]]:
        """
        Generate ZK-TAT token with configured backend.
        
        Returns:
            (token, timing_us) where timing is None for Python backend
        """
        return ZKTATEnhanced.prove(vid, context, backend=self.crypto_backend)
    
    def verify_zktat_token(self, token: Dict, context: str) -> Tuple[bool, Optional[float]]:
        """
        Verify ZK-TAT token with configured backend.
        
        Returns:
            (is_valid, timing_us) where timing is None for Python backend
        """
        return ZKTATEnhanced.verify(token, context, backend=self.crypto_backend)
    
    def set_backend(self, backend: BackendType):
        """Change the backend at runtime."""
        if backend not in ["auto", "native", "python"]:
            raise ValueError(f"Invalid backend: {backend}")
        if backend == "native" and not _NATIVE_AVAILABLE:
            raise ValueError("Native backend not available")
        self.crypto_backend = backend
    
    def get_backend_info(self) -> Dict:
        """Get information about current backend configuration."""
        return {
            'configured_backend': self.crypto_backend,
            'native_available': _NATIVE_AVAILABLE,
            'active_backend': 'native' if (self.crypto_backend in ['auto', 'native'] and _NATIVE_AVAILABLE) else 'python',
        }


# Convenience function for backward compatibility
def get_crypto_backend_status() -> Dict:
    """
    Get status of available cryptographic backends.
    
    Returns:
        Dictionary with backend availability and performance info
    """
    status = {
        'native_available': _NATIVE_AVAILABLE,
        'python_available': True,  # Always available
        'recommended_backend': 'native' if _NATIVE_AVAILABLE else 'python',
    }
    
    if _NATIVE_AVAILABLE:
        # Get native library path
        from crypto_native_bridge import get_native_library_path
        status['native_library_path'] = get_native_library_path()
    
    return status


# Module-level diagnostic
if __name__ == "__main__":
    print("CyberAdapt Enhanced Cryptographic Core")
    print("=" * 60)
    
    status = get_crypto_backend_status()
    print(f"Native backend available: {status['native_available']}")
    print(f"Python backend available: {status['python_available']}")
    print(f"Recommended backend: {status['recommended_backend']}")
    
    if status['native_available']:
        print(f"Native library: {status.get('native_library_path', 'unknown')}")
        
        # Quick test
        print("\nRunning quick test...")
        token, prove_time = ZKTATEnhanced.prove(123, "test", backend="native")
        is_valid, verify_time = ZKTATEnhanced.verify(token, "test", backend="native")
        
        print(f"✅ Prove: {prove_time:.2f} µs")
        print(f"✅ Verify: {verify_time:.2f} µs")
        print(f"✅ Valid: {is_valid}")
    else:
        print("\n⚠️  Native backend not found.")
        print("Build it with: cd native && cargo build --release --lib")
