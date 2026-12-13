// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 InnovLab
#ifndef XMRIG_XLSWORK_H
#define XMRIG_XLSWORK_H

#include <array>
#include <cstdint>
#include <cstring>

namespace xmrig {

// Scruple hashes all 85 bytes. InnovPool leases one aligned 2^32-nonce
// interval per job. The CPU kernel varies the low word, in little endian.
struct XlsWork
{
    using Hash = std::array<uint8_t, 32>;
    static constexpr size_t kNonceOffset = 77;
    static constexpr size_t kHeaderSize = 85;

    bool enabled = false;
    uint64_t base = 0;
    Hash target{};

    static uint64_t readBE(const uint8_t *p)
    {
        uint64_t n = 0;
        for (unsigned i = 0; i < 8; ++i) {
            n = (n << 8) | p[i];
        }
        return n;
    }

    static bool decode(const char *s, size_t size, uint8_t *out, size_t bytes)
    {
        if (!s || size != 2 * bytes) {
            return false;
        }
        for (size_t i = 0; i < size; ++i) {
            const unsigned char c = static_cast<unsigned char>(s[i]);
            unsigned digit = 0;
            if (c >= '0' && c <= '9') {
                digit = c - '0';
            }
            else if ((c | 32) >= 'a' && (c | 32) <= 'f') {
                digit = (c | 32) - 'a' + 10;
            }
            else {
                return false;
            }
            if (i & 1) {
                out[i / 2] |= static_cast<uint8_t>(digit);
            }
            else {
                out[i / 2] = static_cast<uint8_t>(digit << 4);
            }
        }
        return true;
    }

    // Match Scruple's unsigned compact target and floor((2^256 - 1) / diff).
    // The 10^12 limit also bounds the intermediate remainder below 2^56.
    static bool effectiveTarget(uint64_t diff, uint32_t bits, Hash &out)
    {
        const uint32_t exp = bits >> 24;
        if (!diff || diff > 1000000000000ULL || !exp || exp > 32 || (bits & 0x00800000U)) {
            return false;
        }

        Hash network{};
        for (size_t i = 0; i < 3 && i < exp; ++i) {
            network[32 - exp + i] = static_cast<uint8_t>(bits >> (16 - 8 * i));
        }
        if (network == Hash{}) {
            return false;
        }

        uint64_t rem = 0;
        for (auto &b : out) {
            rem = (rem << 8) | 255;
            b = static_cast<uint8_t>(rem / diff);
            rem %= diff;
        }
        if (out < network) {
            out = network;
        }
        return true;
    }

    bool assign(const uint8_t *header, size_t size, uint32_t bits, uint64_t first, uint64_t last,
                uint64_t diff, const Hash &announced)
    {
        if (size != kHeaderSize || header[0] != 1 || (first & UINT32_MAX) || last != (first | UINT32_MAX)) {
            return false;
        }
        for (unsigned i = 0; i < 4; ++i) {
            if (header[73 + i] != static_cast<uint8_t>(bits >> (8 * i))) {
                return false;
            }
        }
        for (unsigned i = 0; i < 8; ++i) {
            if (header[kNonceOffset + i] != static_cast<uint8_t>(first >> (8 * i))) {
                return false;
            }
        }

        Hash expected{};
        if (!effectiveTarget(diff, bits, expected) || expected != announced) {
            return false;
        }

        enabled = true;
        base = first;
        target = expected;
        return true;
    }

    bool accepts(const uint8_t *hash) const { return std::memcmp(hash, target.data(), target.size()) <= 0; }
    uint64_t nonce(uint64_t low) const { return enabled ? base | static_cast<uint32_t>(low) : low; }

    bool operator==(const XlsWork &other) const
    {
        return enabled == other.enabled && (!enabled || (base == other.base && target == other.target));
    }
};

} // namespace xmrig
#endif
