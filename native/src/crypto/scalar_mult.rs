//! Scalar multiplication implementations with timing analysis.
//!
//! This module provides multiple scalar multiplication strategies:
//! - Naive double-and-add (for comparison)
//! - Constant-time implementations using curve25519-dalek
//! - Precomputed table-based methods

use curve25519_dalek::constants::RISTRETTO_BASEPOINT_POINT;
use curve25519_dalek::ristretto::{RistrettoBasepointTable, RistrettoPoint};
use curve25519_dalek::scalar::Scalar;

/// Trait defining a scalar multiplication strategy.
pub trait ScalarMultStrategy {
    /// Multiply a scalar by a point.
    fn multiply(&self, scalar: &Scalar, point: &RistrettoPoint) -> RistrettoPoint;
}

/// Naive double-and-add scalar multiplication (non-constant-time).
/// This is provided for benchmarking and educational purposes only.
pub struct NaiveScalarMult;

impl ScalarMultStrategy for NaiveScalarMult {
    fn multiply(&self, k: &Scalar, p: &RistrettoPoint) -> RistrettoPoint {
        let b = k.to_bytes();
        let mut acc = RistrettoPoint::default();
        let mut first = true;
        
        for i in (0..253).rev() {
            if !first {
                acc = acc + acc;
            }
            if (b[i / 8] >> (i % 8)) & 1 == 1 {
                acc = if first { *p } else { acc + p };
                first = false;
            }
        }
        acc
    }
}

/// Constant-time scalar multiplication using curve25519-dalek's implementation.
pub struct ConstantTimeScalarMult;

impl ScalarMultStrategy for ConstantTimeScalarMult {
    fn multiply(&self, scalar: &Scalar, point: &RistrettoPoint) -> RistrettoPoint {
        scalar * point
    }
}

/// Precomputed table-based scalar multiplication for the base point.
pub struct BasePointTableMult {
    table: &'static RistrettoBasepointTable,
}

impl BasePointTableMult {
    /// Create a new base point table multiplier.
    pub fn new() -> Self {
        Self {
            table: &curve25519_dalek::constants::RISTRETTO_BASEPOINT_TABLE,
        }
    }
}

impl Default for BasePointTableMult {
    fn default() -> Self {
        Self::new()
    }
}

impl ScalarMultStrategy for BasePointTableMult {
    fn multiply(&self, scalar: &Scalar, _point: &RistrettoPoint) -> RistrettoPoint {
        scalar * self.table
    }
}

/// Simple sum-based precomputation (window=1) for benchmarking.
/// Precomputes powers of 2: [P, 2P, 4P, 8P, ...] for bit-by-bit addition.
pub struct SimpleSumPrecompute {
    table: Vec<RistrettoPoint>,
}

impl SimpleSumPrecompute {
    /// Create a new precomputation table for the given point.
    pub fn new(point: &RistrettoPoint) -> Self {
        let mut table = vec![*point];
        for i in 1..253 {
            let prev = table[i - 1];
            table.push(prev + prev);
        }
        Self { table }
    }
    
    /// Create a table for the base point.
    pub fn for_base_point() -> Self {
        Self::new(&RISTRETTO_BASEPOINT_POINT)
    }
}

impl ScalarMultStrategy for SimpleSumPrecompute {
    fn multiply(&self, k: &Scalar, _point: &RistrettoPoint) -> RistrettoPoint {
        let b = k.to_bytes();
        let mut acc = RistrettoPoint::default();
        
        for i in 0..253 {
            if (b[i / 8] >> (i % 8)) & 1 == 1 {
                acc += self.table[i];
            }
        }
        acc
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use curve25519_dalek::constants::RISTRETTO_BASEPOINT_POINT;
    use rand::rngs::OsRng;

    #[test]
    fn test_naive_scalar_mult() {
        let strategy = NaiveScalarMult;
        let k = Scalar::random(&mut OsRng);
        let p = RISTRETTO_BASEPOINT_POINT;
        
        let result = strategy.multiply(&k, &p);
        let expected = k * p;
        
        assert_eq!(result, expected);
    }

    #[test]
    fn test_constant_time_scalar_mult() {
        let strategy = ConstantTimeScalarMult;
        let k = Scalar::random(&mut OsRng);
        let p = RISTRETTO_BASEPOINT_POINT;
        
        let result = strategy.multiply(&k, &p);
        let expected = k * p;
        
        assert_eq!(result, expected);
    }

    #[test]
    fn test_base_point_table_mult() {
        let strategy = BasePointTableMult::new();
        let k = Scalar::random(&mut OsRng);
        let p = RISTRETTO_BASEPOINT_POINT;
        
        let result = strategy.multiply(&k, &p);
        let expected = k * p;
        
        assert_eq!(result, expected);
    }

    #[test]
    fn test_simple_sum_precompute() {
        let p = RISTRETTO_BASEPOINT_POINT;
        let strategy = SimpleSumPrecompute::new(&p);
        let k = Scalar::random(&mut OsRng);
        
        let result = strategy.multiply(&k, &p);
        let expected = k * p;
        
        assert_eq!(result, expected);
    }

    #[test]
    fn test_all_strategies_agree() {
        let k = Scalar::random(&mut OsRng);
        let p = RISTRETTO_BASEPOINT_POINT;
        
        let naive = NaiveScalarMult.multiply(&k, &p);
        let ct = ConstantTimeScalarMult.multiply(&k, &p);
        let table = BasePointTableMult::new().multiply(&k, &p);
        let simple = SimpleSumPrecompute::for_base_point().multiply(&k, &p);
        
        assert_eq!(naive, ct);
        assert_eq!(ct, table);
        assert_eq!(table, simple);
    }
}
