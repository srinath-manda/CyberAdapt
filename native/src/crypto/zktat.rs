//! Zero-Knowledge Token-based Attestation (ZK-TAT) protocol implementation.
//!
//! This module implements the ZK-TAT protocol for privacy-preserving authentication
//! and certification in vehicular networks.

use curve25519_dalek::constants::RISTRETTO_BASEPOINT_TABLE;
use curve25519_dalek::ristretto::{CompressedRistretto, RistrettoBasepointTable, RistrettoPoint};
use curve25519_dalek::scalar::Scalar;
use curve25519_dalek::traits::VartimeMultiscalarMul;
use rand::rngs::OsRng;
use sha2::{Digest, Sha512};

/// ZK-TAT context containing the cryptographic parameters.
pub struct Context {
    /// Generator point g
    pub g: RistrettoPoint,
    /// Generator point h
    pub h: RistrettoPoint,
    /// Precomputed table for g
    pub tg: &'static RistrettoBasepointTable,
    /// Precomputed table for h
    pub th: RistrettoBasepointTable,
}

impl Context {
    /// Create a new ZK-TAT context with standard parameters.
    pub fn new() -> Self {
        let g = curve25519_dalek::constants::RISTRETTO_BASEPOINT_POINT;
        let h = RistrettoPoint::hash_from_bytes::<Sha512>(b"CyberAdapt/ZK-TAT/H/v1");
        let th = RistrettoBasepointTable::create(&h);
        
        Self {
            g,
            h,
            tg: RISTRETTO_BASEPOINT_TABLE,
            th,
        }
    }
}

impl Default for Context {
    fn default() -> Self {
        Self::new()
    }
}

/// A ZK-TAT token: (commitment, challenge, response1, response2)
pub type Token = ([u8; 32], Scalar, Scalar, Scalar);

/// Trait for generating challenges in the ZK-TAT protocol.
pub trait ChallengeGenerator {
    /// Generate a challenge from the context and transcript.
    fn generate_challenge(
        &self,
        ctx: &Context,
        commitment: &[u8],
        response_commitment: &[u8],
        context_data: &[u8],
    ) -> Scalar;
}

/// Standard Fiat-Shamir challenge generator using SHA-512.
pub struct FiatShamirChallenge;

impl ChallengeGenerator for FiatShamirChallenge {
    fn generate_challenge(
        &self,
        ctx: &Context,
        commitment: &[u8],
        response_commitment: &[u8],
        context_data: &[u8],
    ) -> Scalar {
        hash_to_scalar(&[
            b"CyberAdapt/ZK-TAT/v1",
            ctx.g.compress().as_bytes(),
            ctx.h.compress().as_bytes(),
            commitment,
            response_commitment,
            context_data,
        ])
    }
}

/// Trait for proving knowledge in the ZK-TAT protocol.
pub trait TokenProver {
    /// Create a ZK-TAT proof token.
    fn prove(
        &self,
        ctx: &Context,
        vehicle_id: &Scalar,
        randomness: &Scalar,
        context_data: &[u8],
        nonces: Option<(Scalar, Scalar)>,
    ) -> Token;
}

/// Standard ZK-TAT prover implementation.
pub struct StandardProver {
    challenge_gen: FiatShamirChallenge,
}

impl StandardProver {
    /// Create a new standard prover.
    pub fn new() -> Self {
        Self {
            challenge_gen: FiatShamirChallenge,
        }
    }
}

impl Default for StandardProver {
    fn default() -> Self {
        Self::new()
    }
}

impl TokenProver for StandardProver {
    fn prove(
        &self,
        ctx: &Context,
        vehicle_id: &Scalar,
        randomness: &Scalar,
        context_data: &[u8],
        nonces: Option<(Scalar, Scalar)>,
    ) -> Token {
        // Commitment: C = r*G + vid*H
        let commitment = (randomness * ctx.tg) + (vehicle_id * &ctx.th);
        
        // Generate random nonces for zero-knowledge
        let (k1, k2) = nonces.unwrap_or_else(|| {
            (Scalar::random(&mut OsRng), Scalar::random(&mut OsRng))
        });
        
        // Response commitment: R = k1*G + k2*H
        let response_commitment = (&k1 * ctx.tg) + (&k2 * &ctx.th);
        
        let commitment_bytes = commitment.compress().to_bytes();
        
        // Challenge: e = H(protocol_id, G, H, C, R, context)
        let challenge = self.challenge_gen.generate_challenge(
            ctx,
            &commitment_bytes,
            response_commitment.compress().as_bytes(),
            context_data,
        );
        
        // Responses: s1 = k1 + e*r, s2 = k2 + e*vid
        let s1 = k1 + challenge * randomness;
        let s2 = k2 + challenge * vehicle_id;
        
        (commitment_bytes, challenge, s1, s2)
    }
}

/// Trait for verifying ZK-TAT proofs.
pub trait ProofVerifier {
    /// Verify a ZK-TAT proof token.
    fn verify(&self, ctx: &Context, token: &Token, context_data: &[u8]) -> bool;
}

/// Standard ZK-TAT verifier implementation.
pub struct StandardVerifier {
    challenge_gen: FiatShamirChallenge,
}

impl StandardVerifier {
    /// Create a new standard verifier.
    pub fn new() -> Self {
        Self {
            challenge_gen: FiatShamirChallenge,
        }
    }
}

impl Default for StandardVerifier {
    fn default() -> Self {
        Self::new()
    }
}

impl ProofVerifier for StandardVerifier {
    fn verify(&self, ctx: &Context, token: &Token, context_data: &[u8]) -> bool {
        let (commitment_bytes, challenge, s1, s2) = token;
        
        // Decompress commitment
        let commitment = match CompressedRistretto(*commitment_bytes).decompress() {
            Some(p) => p,
            None => return false,
        };
        
        // Recompute response commitment: R' = s1*G + s2*H - e*C
        let recomputed_response = RistrettoPoint::vartime_multiscalar_mul(
            [*s1, *s2, -*challenge],
            [ctx.g, ctx.h, commitment],
        );
        
        // Recompute challenge: e' = H(protocol_id, G, H, C, R', context)
        let recomputed_challenge = self.challenge_gen.generate_challenge(
            ctx,
            commitment_bytes,
            recomputed_response.compress().as_bytes(),
            context_data,
        );
        
        // Verify: e' == e
        recomputed_challenge == *challenge
    }
}

/// Trait for certificate verification.
pub trait CertificateVerifier {
    /// Issue a certificate for a commitment.
    fn issue(
        &self,
        ctx: &Context,
        issuer_key: &Scalar,
        issuer_public_key: &RistrettoPoint,
        commitment: &[u8; 32],
        validity: &[u8],
    ) -> (CompressedRistretto, Scalar);
    
    /// Verify a certificate.
    fn verify_certificate(
        &self,
        ctx: &Context,
        issuer_public_key: &RistrettoPoint,
        commitment: &[u8; 32],
        validity: &[u8],
        certificate: &(CompressedRistretto, Scalar),
    ) -> bool;
}

/// Standard certificate implementation using Schnorr signatures.
pub struct StandardCertificate;

impl CertificateVerifier for StandardCertificate {
    fn issue(
        &self,
        ctx: &Context,
        issuer_key: &Scalar,
        _issuer_public_key: &RistrettoPoint,
        commitment: &[u8; 32],
        validity: &[u8],
    ) -> (CompressedRistretto, Scalar) {
        let k = Scalar::random(&mut OsRng);
        let r_commit = (&k * ctx.tg).compress();
        
        let message = certificate_message(commitment, validity);
        let challenge = hash_to_scalar(&[
            b"CERT",
            r_commit.as_bytes(),
            _issuer_public_key.compress().as_bytes(),
            &message,
        ]);
        
        let response = k + challenge * issuer_key;
        (r_commit, response)
    }
    
    fn verify_certificate(
        &self,
        ctx: &Context,
        issuer_public_key: &RistrettoPoint,
        commitment: &[u8; 32],
        validity: &[u8],
        certificate: &(CompressedRistretto, Scalar),
    ) -> bool {
        let (r_commit_compressed, response) = certificate;
        
        // Decompress R
        let r_commit = match r_commit_compressed.decompress() {
            Some(p) => p,
            None => return false,
        };
        
        let message = certificate_message(commitment, validity);
        let challenge = hash_to_scalar(&[
            b"CERT",
            r_commit_compressed.as_bytes(),
            issuer_public_key.compress().as_bytes(),
            &message,
        ]);
        
        // Verify: s*G = R + e*PK
        let lhs = response * ctx.tg;
        let rhs = RistrettoPoint::vartime_multiscalar_mul(
            [Scalar::ONE, challenge],
            [r_commit, *issuer_public_key],
        );
        
        lhs == rhs
    }
}

/// Helper function to hash multiple byte slices to a scalar.
fn hash_to_scalar(parts: &[&[u8]]) -> Scalar {
    let mut hasher = Sha512::new();
    for part in parts {
        hasher.update((part.len() as u32).to_be_bytes());
        hasher.update(part);
    }
    Scalar::from_hash(hasher)
}

/// Create a certificate message from commitment and validity.
fn certificate_message(commitment: &[u8; 32], validity: &[u8]) -> Vec<u8> {
    let mut message = commitment.to_vec();
    message.extend_from_slice(validity);
    message
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_prove_and_verify() {
        let ctx = Context::new();
        let prover = StandardProver::new();
        let verifier = StandardVerifier::new();
        
        let vehicle_id = hash_to_scalar(&[b"vehicle-identity", b"VIN-0001"]);
        let randomness = Scalar::random(&mut OsRng);
        let context_data = b"telemetry-data";
        
        let token = prover.prove(&ctx, &vehicle_id, &randomness, context_data, None);
        
        assert!(verifier.verify(&ctx, &token, context_data));
    }

    #[test]
    fn test_invalid_token_rejected() {
        let ctx = Context::new();
        let prover = StandardProver::new();
        let verifier = StandardVerifier::new();
        
        let vehicle_id = hash_to_scalar(&[b"vehicle-identity", b"VIN-0001"]);
        let randomness = Scalar::random(&mut OsRng);
        let context_data = b"telemetry-data";
        
        let mut token = prover.prove(&ctx, &vehicle_id, &randomness, context_data, None);
        
        // Corrupt the commitment
        token.0[0] ^= 1;
        
        assert!(!verifier.verify(&ctx, &token, context_data));
    }

    #[test]
    fn test_certificate_issue_and_verify() {
        let ctx = Context::new();
        let cert_verifier = StandardCertificate;
        
        let issuer_key = Scalar::random(&mut OsRng);
        let issuer_pk = &issuer_key * ctx.tg;
        
        let commitment = [42u8; 32];
        let validity = b"epoch-0001";
        
        let certificate = cert_verifier.issue(&ctx, &issuer_key, &issuer_pk, &commitment, validity);
        
        assert!(cert_verifier.verify_certificate(&ctx, &issuer_pk, &commitment, validity, &certificate));
    }

    #[test]
    fn test_nonce_reuse_attack() {
        let ctx = Context::new();
        let prover = StandardProver::new();
        
        let vehicle_id = hash_to_scalar(&[b"vehicle-identity", b"VIN-0001"]);
        let randomness = Scalar::random(&mut OsRng);
        
        let n1 = Scalar::random(&mut OsRng);
        let n2 = Scalar::random(&mut OsRng);
        
        let token_a = prover.prove(&ctx, &vehicle_id, &randomness, b"A", Some((n1, n2)));
        let token_b = prover.prove(&ctx, &vehicle_id, &randomness, b"B", Some((n1, n2)));
        
        // Recover randomness from nonce reuse
        let recovered_r = (token_a.2 - token_b.2) * (token_a.1 - token_b.1).invert();
        
        assert_eq!(recovered_r, randomness);
    }
}
