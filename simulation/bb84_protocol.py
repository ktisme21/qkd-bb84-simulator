# sending qubits, bob measure, basis selection, shifting, error correction, privacy amplification
# import lib
import numpy as np

n = 1000

# Alice generates random bits(0/1) and bases(+/-), bases only quantum have it
alice_bits = np.random.randint(2, size=n)
alice_bases = np.random.randint(2, size=n)

# Bob chooses random bases and measure
bob_bases = np.random.randint(2, size=n)
bob_results = np.where(bob_bases == alice_bases, alice_bits, np.random.randint(2, size=n))

# sifting, alice and bob compare bases, keep only matching ones
sifted_key = bob_results[bob_bases == alice_bases]

#error estimation (compute error rate)
errors = np.sum(sifted_key != bob_results[alice_bases == bob_bases])
qber = errors / len(sifted_key)

# add attack simulation
# analysis result
