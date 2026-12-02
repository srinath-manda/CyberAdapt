"""
Unit tests for backend fallback mechanism.

**Task 6**: Write unit tests for backend fallback mechanism

Tests:
- "auto" mode selects native when available
- "auto" mode falls back to Python when native unavailable
- "python" mode works independently
- Backend switching at runtime
- Error handling for incompatible backends
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Add sim directory to path
sim_dir = Path(__file__).parent.parent / "sim"
sys.path.insert(0, str(sim_dir))

from crypto_gate_enhanced import (
    ZKTATEnhanced,
    CyberAdaptCryptoEngineEnhanced,
    get_crypto_backend_status,
    _NATIVE_AVAILABLE,
)


class TestBackendSelection(unittest.TestCase):
    """Test backend selection logic."""

    def test_auto_mode_with_native_available(self):
        """Test that 'auto' mode selects native when available."""
        if not _NATIVE_AVAILABLE:
            self.skipTest("Native backend not available")
        
        vid = 12345
        context = "test-auto-native"
        
        # Prove with auto backend
        token, prove_time = ZKTATEnhanced.prove(vid, context, backend="auto")
        
        # Should use native backend
        self.assertEqual(token['backend'], 'native')
        self.assertIsNotNone(prove_time, "Native backend should return timing")
        self.assertGreater(prove_time, 0)
        
        # Verify with auto backend
        is_valid, verify_time = ZKTATEnhanced.verify(token, context, backend="auto")
        
        self.assertTrue(is_valid)
        self.assertIsNotNone(verify_time)
        self.assertGreater(verify_time, 0)

    def test_python_mode_works_independently(self):
        """Test that 'python' mode works without native backend."""
        vid = 12345
        context = "test-python-only"
        
        # Prove with Python backend
        with self.assertWarns(DeprecationWarning):
            token, prove_time = ZKTATEnhanced.prove(vid, context, backend="python", smbp=True)
        
        # Should use Python backend
        self.assertEqual(token['backend'], 'python')
        self.assertIsNone(prove_time, "Python backend doesn't return timing")
        
        # Verify with Python backend
        is_valid, verify_time = ZKTATEnhanced.verify(token, context, backend="python")
        
        self.assertTrue(is_valid)
        self.assertIsNone(verify_time)

    def test_native_mode_requires_availability(self):
        """Test that 'native' mode fails gracefully when unavailable."""
        if _NATIVE_AVAILABLE:
            # If native is available, test should work
            vid = 12345
            context = "test-native-explicit"
            
            token, prove_time = ZKTATEnhanced.prove(vid, context, backend="native")
            self.assertEqual(token['backend'], 'native')
            self.assertIsNotNone(prove_time)
            
            is_valid, verify_time = ZKTATEnhanced.verify(token, context, backend="native")
            self.assertTrue(is_valid)
        else:
            # If native unavailable, should raise ValueError
            with self.assertRaises(ValueError) as cm:
                ZKTATEnhanced.prove(123, "test", backend="native")
            
            self.assertIn("not available", str(cm.exception))

    def test_backend_incompatibility_detection(self):
        """Test that mixing backends raises appropriate errors."""
        vid = 12345
        context = "test-mixed-backends"
        
        # Create Python token
        token_python, _ = ZKTATEnhanced.prove(vid, context, backend="python", smbp=False)
        
        if _NATIVE_AVAILABLE:
            # Try to verify Python token with native backend - should fail
            with self.assertRaises(ValueError) as cm:
                ZKTATEnhanced.verify(token_python, context, backend="native")
            
            self.assertIn("incompatible", str(cm.exception).lower())
            
            # Create native token
            token_native, _ = ZKTATEnhanced.prove(vid, context, backend="native")
            
            # Try to verify native token with Python backend - should fail
            with self.assertRaises(ValueError) as cm:
                ZKTATEnhanced.verify(token_native, context, backend="python")
            
            self.assertIn("incompatible", str(cm.exception).lower())

    def test_invalid_backend_string(self):
        """Test that invalid backend strings raise ValueError."""
        with self.assertRaises(ValueError) as cm:
            ZKTATEnhanced.prove(123, "test", backend="invalid")
        
        self.assertIn("Invalid backend", str(cm.exception))

    def test_context_mismatch_detected(self):
        """Test that context mismatch is detected regardless of backend."""
        vid = 12345
        context_prove = "context-A"
        context_verify = "context-B"
        
        # Test with Python backend
        token_python, _ = ZKTATEnhanced.prove(vid, context_prove, backend="python", smbp=False)
        is_valid, _ = ZKTATEnhanced.verify(token_python, context_verify, backend="python")
        self.assertFalse(is_valid, "Python backend should detect context mismatch")
        
        if _NATIVE_AVAILABLE:
            # Test with native backend
            token_native, _ = ZKTATEnhanced.prove(vid, context_prove, backend="native")
            is_valid, _ = ZKTATEnhanced.verify(token_native, context_verify, backend="native")
            self.assertFalse(is_valid, "Native backend should detect context mismatch")


class TestCryptoEngineEnhanced(unittest.TestCase):
    """Test CyberAdaptCryptoEngineEnhanced class."""

    def test_engine_initialization(self):
        """Test engine initialization with different backends."""
        # Auto backend
        engine = CyberAdaptCryptoEngineEnhanced(crypto_backend="auto")
        self.assertEqual(engine.crypto_backend, "auto")
        
        # Python backend
        engine_py = CyberAdaptCryptoEngineEnhanced(crypto_backend="python")
        self.assertEqual(engine_py.crypto_backend, "python")

    def test_engine_token_generation(self):
        """Test token generation through engine."""
        engine = CyberAdaptCryptoEngineEnhanced(crypto_backend="auto")
        
        vid = 12345
        context = "test-engine"
        
        token, timing = engine.generate_zktat_token(vid, context)
        self.assertIsInstance(token, dict)
        self.assertIn('backend', token)
        
        is_valid, verify_timing = engine.verify_zktat_token(token, context)
        self.assertTrue(is_valid)

    def test_engine_runtime_backend_switching(self):
        """Test changing backend at runtime."""
        engine = CyberAdaptCryptoEngineEnhanced(crypto_backend="python")
        
        self.assertEqual(engine.crypto_backend, "python")
        
        # Switch to auto
        engine.set_backend("auto")
        self.assertEqual(engine.crypto_backend, "auto")
        
        # Try to switch to invalid backend
        with self.assertRaises(ValueError):
            engine.set_backend("invalid")

    def test_engine_backend_info(self):
        """Test getting backend information."""
        engine = CyberAdaptCryptoEngineEnhanced(crypto_backend="auto")
        
        info = engine.get_backend_info()
        
        self.assertIn('configured_backend', info)
        self.assertIn('native_available', info)
        self.assertIn('active_backend', info)
        
        self.assertEqual(info['configured_backend'], "auto")
        self.assertEqual(info['native_available'], _NATIVE_AVAILABLE)
        
        if _NATIVE_AVAILABLE:
            self.assertEqual(info['active_backend'], 'native')
        else:
            self.assertEqual(info['active_backend'], 'python')


class TestBackendStatus(unittest.TestCase):
    """Test backend status reporting."""

    def test_get_crypto_backend_status(self):
        """Test backend status function."""
        status = get_crypto_backend_status()
        
        # Check required keys
        self.assertIn('native_available', status)
        self.assertIn('python_available', status)
        self.assertIn('recommended_backend', status)
        
        # Python is always available
        self.assertTrue(status['python_available'])
        
        # Recommended backend should match availability
        if _NATIVE_AVAILABLE:
            self.assertEqual(status['recommended_backend'], 'native')
            self.assertIn('native_library_path', status)
        else:
            self.assertEqual(status['recommended_backend'], 'python')

    def test_is_native_available(self):
        """Test native availability check."""
        result = ZKTATEnhanced.is_native_available()
        self.assertEqual(result, _NATIVE_AVAILABLE)


class TestFallbackWarnings(unittest.TestCase):
    """Test that appropriate warnings are raised."""

    @unittest.skipIf(_NATIVE_AVAILABLE, "Testing fallback warnings when native unavailable")
    def test_auto_fallback_warning(self):
        """Test that warning is raised when auto falls back to Python."""
        with self.assertWarns(RuntimeWarning):
            token, _ = ZKTATEnhanced.prove(123, "test", backend="auto")
        
        # Should use Python backend
        self.assertEqual(token['backend'], 'python')

    def test_python_smbp_deprecation_warning(self):
        """Test that deprecation warning is raised for variable-time SMBP."""
        with self.assertWarns(DeprecationWarning) as cm:
            ZKTATEnhanced.prove(123, "test", backend="python", smbp=True)
        
        self.assertIn("variable-time", str(cm.warning))


if __name__ == '__main__':
    # Run with verbose output
    unittest.main(verbosity=2)
