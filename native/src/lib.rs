//! CyberAdapt Native Cryptographic Library
//!
//! This library provides high-performance, constant-time cryptographic primitives
//! for the CyberAdapt vehicular security framework.
//!
//! # Modules
//!
//! - `crypto`: Core cryptographic primitives including scalar multiplication and ZK-TAT
//!
//! # Examples
//!
//! ```rust,ignore
//! use cyberadapt_native::crypto::{Context, StandardProver, StandardVerifier};
//! use curve25519_dalek::scalar::Scalar;
//!
//! let ctx = Context::new();
//! let prover = StandardProver::new();
//! let verifier = StandardVerifier::new();
//!
//! let vehicle_id = Scalar::random(&mut rand::rngs::OsRng);
//! let randomness = Scalar::random(&mut rand::rngs::OsRng);
//! let context_data = b"telemetry-data";
//!
//! let token = prover.prove(&ctx, &vehicle_id, &randomness, context_data, None);
//! assert!(verifier.verify(&ctx, &token, context_data));
//! ```

pub mod crypto;

// Re-export commonly used types at the crate level
pub use crypto::{
    scalar_mult::{ConstantTimeScalarMult, NaiveScalarMult, ScalarMultStrategy},
    zktat::{
        CertificateVerifier, ChallengeGenerator, Context, ProofVerifier, StandardCertificate,
        StandardProver, StandardVerifier, Token, TokenProver,
    },
};

// ============================================================================
// FFI (Foreign Function Interface) for Python Integration
// ============================================================================

use std::slice;
use std::sync::OnceLock;
use std::time::Instant;
use curve25519_dalek::{ristretto::CompressedRistretto, scalar::Scalar, traits::IsIdentity};
use sha2::{Digest, Sha256};

static CACHED_CTX: OnceLock<Context> = OnceLock::new();

#[inline]
fn shared_ctx() -> &'static Context {
    CACHED_CTX.get_or_init(Context::new)
}

/// FFI-safe result codes
pub const FFI_SUCCESS: i32 = 0;
pub const FFI_ERROR_INVALID_INPUT: i32 = -1;
pub const FFI_ERROR_VERIFICATION_FAILED: i32 = -2;
pub const FFI_ERROR_SERIALIZATION: i32 = -3;

/// FFI structure for passing ZK-TAT tokens across the boundary.
/// Layout: [commitment: 32 bytes][challenge: 32 bytes][s1: 32 bytes][s2: 32 bytes]
#[repr(C)]
pub struct FFIToken {
    pub commitment: [u8; 32],
    pub challenge: [u8; 32],
    pub s1: [u8; 32],
    pub s2: [u8; 32],
}

/// Serialize a Token to FFIToken
fn token_to_ffi(token: &Token) -> FFIToken {
    FFIToken {
        commitment: token.0,
        challenge: token.1.to_bytes(),
        s1: token.2.to_bytes(),
        s2: token.3.to_bytes(),
    }
}

/// Deserialize FFIToken to Token
fn ffi_to_token(ffi_token: &FFIToken) -> Result<Token, &'static str> {
    let challenge_opt = Scalar::from_canonical_bytes(ffi_token.challenge);
    let challenge = if challenge_opt.is_some().into() {
        challenge_opt.unwrap()
    } else {
        return Err("Invalid challenge scalar");
    };
    
    let s1_opt = Scalar::from_canonical_bytes(ffi_token.s1);
    let s1 = if s1_opt.is_some().into() {
        s1_opt.unwrap()
    } else {
        return Err("Invalid s1 scalar");
    };
    
    let s2_opt = Scalar::from_canonical_bytes(ffi_token.s2);
    let s2 = if s2_opt.is_some().into() {
        s2_opt.unwrap()
    } else {
        return Err("Invalid s2 scalar");
    };
    
    Ok((ffi_token.commitment, challenge, s1, s2))
}

/// ZK-TAT prove function exposed via FFI.
///
/// # Safety
/// 
/// This function is unsafe because it:
/// - Dereferences raw pointers
/// - Requires valid memory layout from caller
/// - Assumes valid UTF-8 in context bytes
///
/// # Parameters
///
/// - `vid_bytes`: 32-byte vehicle ID as big-endian scalar
/// - `vid_len`: Must be 32
/// - `context_bytes`: UTF-8 encoded context string
/// - `context_len`: Length of context
/// - `token_out`: Output buffer (must be 128 bytes: 4 × 32)
/// - `prove_time_us_out`: Output pointer for timing in microseconds
///
/// # Returns
///
/// - `FFI_SUCCESS` (0) on success
/// - `FFI_ERROR_INVALID_INPUT` (-1) on invalid input
/// - `FFI_ERROR_SERIALIZATION` (-3) on serialization failure
#[no_mangle]
pub unsafe extern "C" fn zktat_prove_ffi(
    vid_bytes: *const u8,
    vid_len: usize,
    context_bytes: *const u8,
    context_len: usize,
    token_out: *mut u8,
    prove_time_us_out: *mut f64,
) -> i32 {
    // Validate inputs
    if vid_bytes.is_null() || context_bytes.is_null() || token_out.is_null() || prove_time_us_out.is_null() {
        return FFI_ERROR_INVALID_INPUT;
    }
    
    if vid_len != 32 {
        return FFI_ERROR_INVALID_INPUT;
    }
    
    // Convert to safe slices
    let vid_slice = slice::from_raw_parts(vid_bytes, vid_len);
    let context_slice = slice::from_raw_parts(context_bytes, context_len);
    
    // Parse vehicle ID as scalar
    let mut vid_array = [0u8; 32];
    vid_array.copy_from_slice(vid_slice);
    
    let vid_opt = Scalar::from_canonical_bytes(vid_array);
    let vehicle_id = if vid_opt.is_some().into() {
        vid_opt.unwrap()
    } else {
        // Fallback: reduce modulo order
        Scalar::from_bytes_mod_order(vid_array)
    };
    
    // Generate random blinding factor
    let randomness = Scalar::random(&mut rand::rngs::OsRng);
    
    // Use cached context and prover
    let ctx = shared_ctx();
    let prover = StandardProver::new();
    
    // Measure proving time
    let start = Instant::now();
    let token = prover.prove(&ctx, &vehicle_id, &randomness, context_slice, None);
    let elapsed = start.elapsed();
    
    // Convert to microseconds
    *prove_time_us_out = elapsed.as_secs_f64() * 1_000_000.0;
    
    // Serialize token
    let ffi_token = token_to_ffi(&token);
    
    // Write to output buffer (128 bytes: 4 × 32)
    let out_slice = slice::from_raw_parts_mut(token_out, 128);
    out_slice[0..32].copy_from_slice(&ffi_token.commitment);
    out_slice[32..64].copy_from_slice(&ffi_token.challenge);
    out_slice[64..96].copy_from_slice(&ffi_token.s1);
    out_slice[96..128].copy_from_slice(&ffi_token.s2);
    
    FFI_SUCCESS
}

/// ZK-TAT verify function exposed via FFI.
///
/// # Safety
///
/// This function is unsafe because it:
/// - Dereferences raw pointers
/// - Requires valid memory layout from caller
/// - Assumes valid UTF-8 in context bytes
///
/// # Parameters
///
/// - `token_bytes`: 128-byte serialized token (4 × 32)
/// - `token_len`: Must be 128
/// - `context_bytes`: UTF-8 encoded context string
/// - `context_len`: Length of context
/// - `valid_out`: Output pointer for verification result (1 = valid, 0 = invalid)
/// - `verify_time_us_out`: Output pointer for timing in microseconds
///
/// # Returns
///
/// - `FFI_SUCCESS` (0) on successful execution (check `valid_out` for verification result)
/// - `FFI_ERROR_INVALID_INPUT` (-1) on invalid input
/// - `FFI_ERROR_SERIALIZATION` (-3) on deserialization failure
#[no_mangle]
pub unsafe extern "C" fn zktat_verify_ffi(
    token_bytes: *const u8,
    token_len: usize,
    context_bytes: *const u8,
    context_len: usize,
    valid_out: *mut i32,
    verify_time_us_out: *mut f64,
) -> i32 {
    // Validate inputs
    if token_bytes.is_null() || context_bytes.is_null() || valid_out.is_null() || verify_time_us_out.is_null() {
        return FFI_ERROR_INVALID_INPUT;
    }
    
    if token_len != 128 {
        return FFI_ERROR_INVALID_INPUT;
    }
    
    // Convert to safe slices
    let token_slice = slice::from_raw_parts(token_bytes, token_len);
    let context_slice = slice::from_raw_parts(context_bytes, context_len);
    
    // Deserialize token
    let ffi_token = FFIToken {
        commitment: token_slice[0..32].try_into().unwrap(),
        challenge: token_slice[32..64].try_into().unwrap(),
        s1: token_slice[64..96].try_into().unwrap(),
        s2: token_slice[96..128].try_into().unwrap(),
    };
    
    let token = match ffi_to_token(&ffi_token) {
        Ok(t) => t,
        Err(_) => return FFI_ERROR_SERIALIZATION,
    };
    
    // Use cached context and verifier
    let ctx = shared_ctx();
    let verifier = StandardVerifier::new();
    
    // Measure verification time
    let start = Instant::now();
    let is_valid = verifier.verify(&ctx, &token, context_slice);
    let elapsed = start.elapsed();
    
    // Convert to microseconds
    *verify_time_us_out = elapsed.as_secs_f64() * 1_000_000.0;
    
    // Write result
    *valid_out = if is_valid { 1 } else { 0 };
    
    FFI_SUCCESS
}

/// Prove ZK-TAT with an enrolled (vid, randomness) pair so commitment C stays fixed across beacons.
///
/// # Safety
/// All non-null pointers must point to valid buffers of the documented sizes.
#[no_mangle]
pub unsafe extern "C" fn zktat_prove_enrolled_ffi(
    vid_bytes: *const u8,
    vid_len: usize,
    rand_bytes: *const u8,
    rand_len: usize,
    context_bytes: *const u8,
    context_len: usize,
    token_out: *mut u8,
    prove_time_us_out: *mut f64,
) -> i32 {
    if vid_bytes.is_null()
        || rand_bytes.is_null()
        || context_bytes.is_null()
        || token_out.is_null()
        || prove_time_us_out.is_null()
    {
        return FFI_ERROR_INVALID_INPUT;
    }
    if vid_len != 32 || rand_len != 32 {
        return FFI_ERROR_INVALID_INPUT;
    }

    let vid_slice = slice::from_raw_parts(vid_bytes, 32);
    let rand_slice = slice::from_raw_parts(rand_bytes, 32);
    let context_slice = slice::from_raw_parts(context_bytes, context_len);

    let mut vid_arr = [0u8; 32];
    vid_arr.copy_from_slice(vid_slice);
    let vehicle_id = Scalar::from_bytes_mod_order(vid_arr);

    let mut rand_arr = [0u8; 32];
    rand_arr.copy_from_slice(rand_slice);
    let randomness = Scalar::from_bytes_mod_order(rand_arr);

    let ctx = shared_ctx();
    let prover = StandardProver::new();

    let start = Instant::now();
    let token = prover.prove(&ctx, &vehicle_id, &randomness, context_slice, None);
    let elapsed = start.elapsed();

    *prove_time_us_out = elapsed.as_secs_f64() * 1_000_000.0;

    let ffi_token = token_to_ffi(&token);
    let out_slice = slice::from_raw_parts_mut(token_out, 128);
    out_slice[0..32].copy_from_slice(&ffi_token.commitment);
    out_slice[32..64].copy_from_slice(&ffi_token.challenge);
    out_slice[64..96].copy_from_slice(&ffi_token.s1);
    out_slice[96..128].copy_from_slice(&ffi_token.s2);

    FFI_SUCCESS
}

/// Issue an RSU Schnorr certificate (64 bytes: R_compressed || s) over a commitment C and validity epoch.
///
/// # Safety
/// All pointers must be valid for the specified lengths.
#[no_mangle]
pub unsafe extern "C" fn rsu_cert_issue_ffi(
    issuer_sk_bytes: *const u8,
    commitment_bytes: *const u8,
    validity_bytes: *const u8,
    validity_len: usize,
    cert_out: *mut u8,
    issuer_pk_out: *mut u8,
) -> i32 {
    if issuer_sk_bytes.is_null()
        || commitment_bytes.is_null()
        || validity_bytes.is_null()
        || cert_out.is_null()
        || issuer_pk_out.is_null()
    {
        return FFI_ERROR_INVALID_INPUT;
    }

    let mut sk_arr = [0u8; 32];
    sk_arr.copy_from_slice(slice::from_raw_parts(issuer_sk_bytes, 32));
    let issuer_sk = Scalar::from_bytes_mod_order(sk_arr);

    let mut commit_arr = [0u8; 32];
    commit_arr.copy_from_slice(slice::from_raw_parts(commitment_bytes, 32));
    let validity = slice::from_raw_parts(validity_bytes, validity_len);

    let ctx = shared_ctx();
    let issuer_pk = &issuer_sk * ctx.tg;
    let (r_comp, resp) = StandardCertificate.issue(&ctx, &issuer_sk, &issuer_pk, &commit_arr, validity);

    let cert_slice = slice::from_raw_parts_mut(cert_out, 64);
    cert_slice[0..32].copy_from_slice(r_comp.as_bytes());
    cert_slice[32..64].copy_from_slice(&resp.to_bytes());

    let pk_slice = slice::from_raw_parts_mut(issuer_pk_out, 32);
    pk_slice.copy_from_slice(issuer_pk.compress().as_bytes());

    FFI_SUCCESS
}

/// Verify an RSU Schnorr certificate (64 bytes) over a commitment C and validity epoch.
///
/// # Safety
/// All pointers must be valid for the specified lengths.
#[no_mangle]
pub unsafe extern "C" fn rsu_cert_verify_ffi(
    issuer_pk_bytes: *const u8,
    commitment_bytes: *const u8,
    validity_bytes: *const u8,
    validity_len: usize,
    cert_bytes: *const u8,
    valid_out: *mut i32,
) -> i32 {
    use curve25519_dalek::ristretto::CompressedRistretto;

    if issuer_pk_bytes.is_null()
        || commitment_bytes.is_null()
        || validity_bytes.is_null()
        || cert_bytes.is_null()
        || valid_out.is_null()
    {
        return FFI_ERROR_INVALID_INPUT;
    }

    let mut pk_arr = [0u8; 32];
    pk_arr.copy_from_slice(slice::from_raw_parts(issuer_pk_bytes, 32));
    let issuer_pk = match CompressedRistretto(pk_arr).decompress() {
        Some(p) => p,
        None => {
            *valid_out = 0;
            return FFI_SUCCESS;
        }
    };

    let mut commit_arr = [0u8; 32];
    commit_arr.copy_from_slice(slice::from_raw_parts(commitment_bytes, 32));
    let validity = slice::from_raw_parts(validity_bytes, validity_len);

    let cert_slice = slice::from_raw_parts(cert_bytes, 64);
    let mut r_arr = [0u8; 32];
    let mut s_arr = [0u8; 32];
    r_arr.copy_from_slice(&cert_slice[0..32]);
    s_arr.copy_from_slice(&cert_slice[32..64]);

    let s_opt = Scalar::from_canonical_bytes(s_arr);
    let resp = if s_opt.is_some().into() {
        s_opt.unwrap()
    } else {
        *valid_out = 0;
        return FFI_SUCCESS;
    };

    let ctx = shared_ctx();
    let ok = StandardCertificate.verify_certificate(
        &ctx,
        &issuer_pk,
        &commit_arr,
        validity,
        &(CompressedRistretto(r_arr), resp),
    );
    *valid_out = if ok { 1 } else { 0 };
    FFI_SUCCESS
}

/// Generate a Ristretto255 ECDH/DH keypair `(sk: [u8; 32], pk: [u8; 32])` for V2V/RSU key agreement.
#[no_mangle]
pub unsafe extern "C" fn r255_dh_keygen_ffi(
    sk_out: *mut u8,
    pk_out: *mut u8,
) -> i32 {
    if sk_out.is_null() || pk_out.is_null() {
        return FFI_ERROR_INVALID_INPUT;
    }
    let sk = Scalar::random(&mut rand::rngs::OsRng);
    let pk = (&sk * shared_ctx().tg).compress().to_bytes();
    slice::from_raw_parts_mut(sk_out, 32).copy_from_slice(&sk.to_bytes());
    slice::from_raw_parts_mut(pk_out, 32).copy_from_slice(&pk);
    FFI_SUCCESS
}

/// Derive a 32-byte domain-separated Ristretto255 ECDH shared session key for `epoch_ctx`.
#[no_mangle]
pub unsafe extern "C" fn r255_dh_agree_ffi(
    my_sk_ptr: *const u8,
    peer_pk_ptr: *const u8,
    epoch_ctx_ptr: *const u8,
    epoch_ctx_len: usize,
    shared_key_out: *mut u8,
) -> i32 {
    if my_sk_ptr.is_null() || peer_pk_ptr.is_null() || shared_key_out.is_null() {
        return FFI_ERROR_INVALID_INPUT;
    }
    if epoch_ctx_len > 0 && epoch_ctx_ptr.is_null() {
        return FFI_ERROR_INVALID_INPUT;
    }
    let mut sk_arr = [0u8; 32];
    sk_arr.copy_from_slice(slice::from_raw_parts(my_sk_ptr, 32));
    let mut pk_arr = [0u8; 32];
    pk_arr.copy_from_slice(slice::from_raw_parts(peer_pk_ptr, 32));

    let sk = Scalar::from_bytes_mod_order(sk_arr);
    let peer_pk = match CompressedRistretto(pk_arr).decompress() {
        Some(p) if !p.is_identity() => p,
        _ => return FFI_ERROR_SERIALIZATION,
    };
    let shared_pt = (sk * peer_pk).compress();
    let epoch_ctx = if epoch_ctx_len > 0 {
        slice::from_raw_parts(epoch_ctx_ptr, epoch_ctx_len)
    } else {
        b""
    };
    let mut h = Sha256::new();
    h.update(b"CyberAdapt/R255-ECDH/v1");
    h.update(&(epoch_ctx.len() as u32).to_be_bytes());
    h.update(epoch_ctx);
    h.update(shared_pt.as_bytes());
    let key: [u8; 32] = h.finalize().into();
    slice::from_raw_parts_mut(shared_key_out, 32).copy_from_slice(&key);
    FFI_SUCCESS
}

#[cfg(test)]
mod ffi_tests {
    use super::*;
    
    #[test]
    fn test_ffi_roundtrip() {
        let vid_bytes = Scalar::random(&mut rand::rngs::OsRng).to_bytes();
        let context = b"test-context-data";
        
        let mut token_buffer = [0u8; 128];
        let mut prove_time = 0.0f64;
        
        // Prove
        let result = unsafe {
            zktat_prove_ffi(
                vid_bytes.as_ptr(),
                32,
                context.as_ptr(),
                context.len(),
                token_buffer.as_mut_ptr(),
                &mut prove_time as *mut f64,
            )
        };
        
        assert_eq!(result, FFI_SUCCESS);
        assert!(prove_time > 0.0);
        
        // Verify
        let mut is_valid = 0i32;
        let mut verify_time = 0.0f64;
        
        let result = unsafe {
            zktat_verify_ffi(
                token_buffer.as_ptr(),
                128,
                context.as_ptr(),
                context.len(),
                &mut is_valid as *mut i32,
                &mut verify_time as *mut f64,
            )
        };
        
        assert_eq!(result, FFI_SUCCESS);
        assert_eq!(is_valid, 1);
        assert!(verify_time > 0.0);
        
        println!("FFI roundtrip: prove={:.2}µs, verify={:.2}µs", prove_time, verify_time);
    }
    
    #[test]
    fn test_ffi_invalid_token() {
        let vid_bytes = Scalar::random(&mut rand::rngs::OsRng).to_bytes();
        let context = b"test-context";
        
        let mut token_buffer = [0u8; 128];
        let mut prove_time = 0.0f64;
        
        // Prove
        unsafe {
            zktat_prove_ffi(
                vid_bytes.as_ptr(),
                32,
                context.as_ptr(),
                context.len(),
                token_buffer.as_mut_ptr(),
                &mut prove_time as *mut f64,
            )
        };
        
        // Corrupt token
        token_buffer[0] ^= 1;
        
        // Verify should fail
        let mut is_valid = 0i32;
        let mut verify_time = 0.0f64;
        
        let result = unsafe {
            zktat_verify_ffi(
                token_buffer.as_ptr(),
                128,
                context.as_ptr(),
                context.len(),
                &mut is_valid as *mut i32,
                &mut verify_time as *mut f64,
            )
        };
        
        assert_eq!(result, FFI_SUCCESS);
        assert_eq!(is_valid, 0); // Should be invalid
    }

    #[test]
    fn test_ffi_enrolled_and_rsu_cert() {
        let vid_bytes = Scalar::random(&mut rand::rngs::OsRng).to_bytes();
        let rand_bytes = Scalar::random(&mut rand::rngs::OsRng).to_bytes();
        let issuer_sk = Scalar::random(&mut rand::rngs::OsRng).to_bytes();
        let context = b"telemetry|10.0|1";
        let validity = b"epoch-0001";

        let mut token_buf = [0u8; 128];
        let mut prove_time = 0.0f64;
        let rc = unsafe {
            zktat_prove_enrolled_ffi(
                vid_bytes.as_ptr(),
                32,
                rand_bytes.as_ptr(),
                32,
                context.as_ptr(),
                context.len(),
                token_buf.as_mut_ptr(),
                &mut prove_time as *mut f64,
            )
        };
        assert_eq!(rc, FFI_SUCCESS);

        let mut cert = [0u8; 64];
        let mut issuer_pk = [0u8; 32];
        let rc_issue = unsafe {
            rsu_cert_issue_ffi(
                issuer_sk.as_ptr(),
                token_buf[0..32].as_ptr(),
                validity.as_ptr(),
                validity.len(),
                cert.as_mut_ptr(),
                issuer_pk.as_mut_ptr(),
            )
        };
        assert_eq!(rc_issue, FFI_SUCCESS);

        let mut cert_ok = 0i32;
        let rc_ver = unsafe {
            rsu_cert_verify_ffi(
                issuer_pk.as_ptr(),
                token_buf[0..32].as_ptr(),
                validity.as_ptr(),
                validity.len(),
                cert.as_ptr(),
                &mut cert_ok as *mut i32,
            )
        };
        assert_eq!(rc_ver, FFI_SUCCESS);
        assert_eq!(cert_ok, 1);

        let mut tok_ok = 0i32;
        let mut ver_time = 0.0f64;
        let rc_tok = unsafe {
            zktat_verify_ffi(
                token_buf.as_ptr(),
                128,
                context.as_ptr(),
                context.len(),
                &mut tok_ok as *mut i32,
                &mut ver_time as *mut f64,
            )
        };
        assert_eq!(rc_tok, FFI_SUCCESS);
        assert_eq!(tok_ok, 1);
    }

    #[test]
    fn test_ffi_ecdh_key_exchange() {
        let mut sk_a = [0u8; 32];
        let mut pk_a = [0u8; 32];
        let mut sk_b = [0u8; 32];
        let mut pk_b = [0u8; 32];
        assert_eq!(unsafe { r255_dh_keygen_ffi(sk_a.as_mut_ptr(), pk_a.as_mut_ptr()) }, FFI_SUCCESS);
        assert_eq!(unsafe { r255_dh_keygen_ffi(sk_b.as_mut_ptr(), pk_b.as_mut_ptr()) }, FFI_SUCCESS);

        let ep1 = b"epoch-1";
        let ep2 = b"epoch-2";
        let mut k_ab = [0u8; 32];
        let mut k_ba = [0u8; 32];
        let mut k_ab2 = [0u8; 32];
        assert_eq!(unsafe { r255_dh_agree_ffi(sk_a.as_ptr(), pk_b.as_ptr(), ep1.as_ptr(), ep1.len(), k_ab.as_mut_ptr()) }, FFI_SUCCESS);
        assert_eq!(unsafe { r255_dh_agree_ffi(sk_b.as_ptr(), pk_a.as_ptr(), ep1.as_ptr(), ep1.len(), k_ba.as_mut_ptr()) }, FFI_SUCCESS);
        assert_eq!(k_ab, k_ba);
        assert_eq!(unsafe { r255_dh_agree_ffi(sk_a.as_ptr(), pk_b.as_ptr(), ep2.as_ptr(), ep2.len(), k_ab2.as_mut_ptr()) }, FFI_SUCCESS);
        assert_ne!(k_ab, k_ab2);
    }
}
