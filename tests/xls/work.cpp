// SPDX-License-Identifier: GPL-3.0-or-later
#include "base/net/stratum/XlsWork.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>

using xmrig::XlsWork;

int main(int argc, char **argv)
{
    XlsWork::Hash target{};
    if (argc == 3) {
        if (!XlsWork::effectiveTarget(std::strtoull(argv[1], nullptr, 10),
                                      static_cast<uint32_t>(std::strtoul(argv[2], nullptr, 16)), target)) {
            std::puts("invalid");
            return 0;
        }
        for (uint8_t b : target) {
            std::printf("%02x", static_cast<unsigned>(b));
        }
        std::puts("");
        return 0;
    }

    uint8_t header[XlsWork::kHeaderSize] = {1};
    XlsWork work;
    assert(!work.enabled && work.nonce(0x123456789ULL) == 0x123456789ULL);
    const uint64_t first = 0xfedcba9800000000ULL;
    const uint64_t last = first | UINT32_MAX;
    const uint32_t bits = 0x1d030721;
    assert(XlsWork::decode("2107031D0000000098BaDcFe", 24, header + 73, 12));
    assert(XlsWork::effectiveTarget(4096, bits, target));
    assert(target[0] == 0 && target[1] == 15 && target[31] == 255);
    assert(!work.assign(header, 84, bits, first, last, 4096, target));
    assert(!work.assign(header, 85, bits, first + 1, last, 4096, target));
    assert(!work.assign(header, 85, bits, first, last - 1, 4096, target));
    assert(!work.assign(header, 85, bits + 1, first, last, 4096, target));
    assert(!work.assign(header, 85, bits, first, last, 4095, target));
    header[0] = 0;
    assert(!work.assign(header, 85, bits, first, last, 4096, target));
    header[0] = 1;
    header[81] ^= 1;
    assert(!work.assign(header, 85, bits, first, last, 4096, target));
    header[81] ^= 1;
    assert(work.assign(header, 85, bits, first, last, 4096, target));
    assert(work.nonce(0x98765432ULL) == 0xfedcba9898765432ULL);
    assert(work.nonce(UINT32_MAX) == last);
    assert(work.accepts(target.data()));
    auto hash = target;
    hash[31]--;
    assert(work.accepts(hash.data()));
    hash.fill(0);
    hash[1] = 16;
    assert(!work.accepts(hash.data()));
    hash.fill(0);
    hash[31] = 0xff;
    assert(work.accepts(hash.data()));
    assert(!XlsWork::decode("10", 2, hash.data(), hash.size()));
    assert(!XlsWork::decode("0g", 2, hash.data(), 1));
    assert(!XlsWork::decode("0\0", 2, hash.data(), 1));
    assert(XlsWork::decode("0123456789abcdef", 16, hash.data(), 8));
    assert(XlsWork::readBE(hash.data()) == 0x0123456789abcdefULL);
    std::puts("XLS header, nonce, target and digest checks passed");
}
