//! Cryptographic primitives module for CyberAdapt.
//!
//! This module provides constant-time cryptographic operations including:
//! - Scalar multiplication with various optimization strategies
//! - Zero-Knowledge Token-based Attestation (ZK-TAT) protocol
//! - Hierarchical Policy Obfuscation (H-PO)
//! - Bloom filter operations for revocation checking

pub mod scalar_mult;
pub mod zktat;

#[cfg(test)]
mod scalar_mult_property_tests;

// Re-export commonly used types
pub use scalar_mult::{ConstantTimeScalarMult, NaiveScalarMult, ScalarMultStrategy};
pub use zktat::{
    CertificateVerifier, ChallengeGenerator, Context, ProofVerifier, Token, TokenProver,
};
