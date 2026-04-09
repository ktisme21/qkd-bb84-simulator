# core/error_correction.py
"""
Simple error correction for BB84 QKD simulation.
Implements a simplified CASCADE-inspired protocol for educational purposes.
"""

from typing import List, Tuple
import random


def compute_parity(bits: List[int]) -> int:
    """Compute parity (XOR) of a list of bits."""
    return sum(bits) % 2


def binary_search_error(
    alice_bits: List[int],
    bob_bits: List[int],
    start: int,
    end: int
) -> int:
    """
    Binary search to find error position in a block.
    Returns the index of the first error found, or -1 if no error.
    """
    if start >= end:
        return -1
    
    if end - start == 1:
        # Base case: single bit
        if alice_bits[start] != bob_bits[start]:
            return start
        return -1
    
    # Split block in half
    mid = (start + end) // 2
    
    # Check parity of first half
    alice_parity = compute_parity(alice_bits[start:mid])
    bob_parity = compute_parity(bob_bits[start:mid])
    
    if alice_parity != bob_parity:
        # Error in first half
        return binary_search_error(alice_bits, bob_bits, start, mid)
    else:
        # Error in second half (if any)
        return binary_search_error(alice_bits, bob_bits, mid, end)


def simple_cascade(
    alice_bits: List[int],
    bob_bits: List[int],
    estimated_error_rate: float,
    max_passes: int = 4
) -> Tuple[List[int], List[int], int]:
    """
    Simplified CASCADE error correction protocol.
    
    Args:
        alice_bits: Alice's sifted key
        bob_bits: Bob's sifted key (may have errors)
        estimated_error_rate: Estimated QBER for block sizing
        max_passes: Maximum number of CASCADE passes
    
    Returns:
        Tuple of (corrected_alice, corrected_bob, bits_disclosed)
        where bits_disclosed counts parity information leaked
    """
    if len(alice_bits) != len(bob_bits):
        raise ValueError("Alice and Bob must have same key length")
    
    n = len(alice_bits)
    if n == 0:
        return [], [], 0
    
    # Make working copies
    alice_working = alice_bits.copy()
    bob_working = bob_bits.copy()
    
    bits_disclosed = 0  # Track information leakage
    
    # Determine initial block size based on estimated error rate
    # Rule of thumb: block_size ≈ 0.73 / error_rate
    if estimated_error_rate > 0:
        initial_block_size = max(4, min(n, int(0.73 / estimated_error_rate)))
    else:
        initial_block_size = n  # No errors expected
    
    # Perform multiple passes with different block sizes
    for pass_num in range(max_passes):
        # Calculate block size for this pass
        # Each pass uses smaller blocks (roughly halving each time)
        block_size = max(2, initial_block_size // (2 ** pass_num))
        
        if block_size > n:
            break
        
        # Shuffle blocks in passes after the first for better error detection
        if pass_num > 0:
            # Create random permutation
            indices = list(range(n))
            random.shuffle(indices)
            alice_working = [alice_working[i] for i in indices]
            bob_working = [bob_working[i] for i in indices]
        
        # Process blocks
        errors_found = 0
        for block_start in range(0, n, block_size):
            block_end = min(block_start + block_size, n)
            
            # Compute and compare parities
            alice_parity = compute_parity(alice_working[block_start:block_end])
            bob_parity = compute_parity(bob_working[block_start:block_end])
            bits_disclosed += 1  # Parity bit leaked
            
            if alice_parity != bob_parity:
                # Error detected in this block - use binary search
                error_idx = binary_search_error(
                    alice_working, bob_working, block_start, block_end
                )
                
                if error_idx != -1:
                    # Correct the error on Bob's side
                    bob_working[error_idx] ^= 1  # Flip bit
                    errors_found += 1
                    # Binary search reveals log2(block_size) bits of information
                    import math
                    bits_disclosed += int(math.ceil(math.log2(block_end - block_start)))
        
        # If no errors found in this pass, we're done
        if errors_found == 0:
            break
        
        # Restore original order if we shuffled
        if pass_num > 0:
            # Reverse the permutation
            inverse_indices = [0] * n
            for i, idx in enumerate(indices):
                inverse_indices[idx] = i
            alice_working = [alice_working[i] for i in inverse_indices]
            bob_working = [bob_working[i] for i in inverse_indices]
    
    return alice_working, bob_working, bits_disclosed


def error_correction(
    alice_bits: List[int],
    bob_bits: List[int],
    qber: float,
    method: str = "cascade"
) -> Tuple[List[int], List[int], int]:
    """
    Public API for error correction.
    
    Args:
        alice_bits: Alice's sifted key
        bob_bits: Bob's sifted key (may have errors)
        qber: Measured QBER for parameter selection
        method: Error correction method ("cascade" or "none")
    
    Returns:
        Tuple of (alice_corrected, bob_corrected, leaked_bits)
    """
    if method == "none" or len(alice_bits) == 0:
        return alice_bits.copy(), bob_bits.copy(), 0
    
    if method == "cascade":
        return simple_cascade(alice_bits, bob_bits, qber, max_passes=4)
    
    raise ValueError(f"Unknown error correction method: {method}")


def verify_correction(alice_bits: List[int], bob_bits: List[int]) -> Tuple[bool, int]:
    """
    Verify that error correction succeeded.
    
    Returns:
        Tuple of (success: bool, remaining_errors: int)
    """
    if len(alice_bits) != len(bob_bits):
        return False, -1
    
    errors = sum(1 for a, b in zip(alice_bits, bob_bits) if a != b)
    return (errors == 0), errors