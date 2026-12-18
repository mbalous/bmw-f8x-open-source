/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Bounded execution of the stock startup routines in PCP2 code RAM. */

#include "qemu/osdep.h"
#include "qemu/bitops.h"
#include "qemu/bswap.h"
#include "qemu/error-report.h"
#include "system/address-spaces.h"
#include "system/memory.h"
#include "mevd17_pcp.h"

enum {
    PCP_R0 = 0,
    PCP_COPY_SRC = 4,
    PCP_COPY_DST = 5,
    PCP_R7 = 7,
    PCP_CONTEXT_BYTES = 32,
    PCP_MAX_INSTRUCTIONS = 512,
};

typedef struct PcpContext {
    uint32_t r[8];
    uint32_t pc;
    bool zero;
    bool carry;
    bool negative;
    bool overflow;
} PcpContext;

static void pcp_result(PcpContext *ctx, uint32_t value)
{
    ctx->zero = value == 0;
    ctx->negative = (int32_t)value < 0;
}

static uint32_t pcp_add(PcpContext *ctx, uint32_t left, uint32_t right)
{
    uint32_t value = left + right;

    pcp_result(ctx, value);
    ctx->carry = value < left;
    ctx->overflow = (int32_t)(~(left ^ right) & (left ^ value)) < 0;
    return value;
}

static uint32_t pcp_sub(PcpContext *ctx, uint32_t left, uint32_t right)
{
    uint32_t value = left - right;

    pcp_result(ctx, value);
    ctx->carry = left < right;
    ctx->overflow = (int32_t)((left ^ right) & (left ^ value)) < 0;
    return value;
}

static bool fpi_read(uint32_t address, unsigned size, uint32_t *value)
{
    uint8_t bytes[4] = {0};

    if (address_space_read(&address_space_memory, address,
                           MEMTXATTRS_UNSPECIFIED, bytes, size) != MEMTX_OK) {
        return false;
    }
    *value = ldl_le_p(bytes);
    return true;
}

static bool fpi_write(uint32_t address, unsigned size, uint32_t value)
{
    uint8_t bytes[4];

    stl_le_p(bytes, value);
    return address_space_write(&address_space_memory, address,
                               MEMTXATTRS_UNSPECIFIED, bytes, size) == MEMTX_OK;
}

static bool pcp_copy(PcpContext *ctx, uint16_t op)
{
    static const int stride[] = {0, 1, -1};
    unsigned size = 1u << (op & 3);
    unsigned count = extract32(op, 2, 3);
    unsigned src_mode = extract32(op, 7, 2);
    unsigned dst_mode = extract32(op, 9, 2);
    uint32_t value;

    /* Only the unconditional fixed/increment/decrement modes are modeled. */
    if (size > 4 || (op & 0x60) || src_mode == 3 || dst_mode == 3) {
        return false;
    }
    if (!count) {
        count = 8;
    }
    for (unsigned i = 0; i < count; i++) {
        if (!fpi_read(ctx->r[PCP_COPY_SRC], size, &value) ||
            !fpi_write(ctx->r[PCP_COPY_DST], size, value)) {
            return false;
        }
        ctx->r[PCP_COPY_SRC] += stride[src_mode] * (int)size;
        ctx->r[PCP_COPY_DST] += stride[dst_mode] * (int)size;
    }
    return true;
}

static bool pcp_condition(const PcpContext *ctx, unsigned condition, bool *take)
{
    switch (condition) {
    case 0:  /* unconditional */
        *take = true;
        return true;
    case 1:  /* Z */
        *take = ctx->zero;
        return true;
    case 2:  /* NZ */
        *take = !ctx->zero;
        return true;
    case 4:  /* C / unsigned less than */
        *take = ctx->carry;
        return true;
    case 5:  /* unsigned greater than */
        *take = !ctx->carry && !ctx->zero;
        return true;
    case 6:  /* signed less than */
        *take = ctx->negative != ctx->overflow;
        return true;
    case 8:  /* N */
        *take = ctx->negative;
        return true;
    case 9:  /* NN */
        *take = !ctx->negative;
        return true;
    case 11: /* NC / unsigned greater than or equal */
        *take = !ctx->carry;
        return true;
    case 13: /* signed less than or equal */
        *take = ctx->zero || ctx->negative != ctx->overflow;
        return true;
    default:
        return false;
    }
}

static bool pcp_branch(PcpContext *ctx, uint16_t op, const uint8_t *code,
                       size_t code_size)
{
    bool take;

    if (!pcp_condition(ctx, extract32(op, 6, 4), &take)) {
        return false;
    }
    if (op & 0x0800) { /* JC.A, absolute word address in the extension */
        if (ctx->pc + 2 > code_size) {
            return false;
        }
        uint16_t target = lduw_le_p(code + ctx->pc);

        ctx->pc = take ? 2u * target : ctx->pc + 2;
    } else if (take) { /* JC, signed word displacement */
        ctx->pc += 2 * sextract32(op, 0, 6);
    }
    return true;
}

static bool pcp_register_op(PcpContext *ctx, uint16_t op)
{
    unsigned reg = extract32(op, 6, 3);
    uint32_t src = ctx->r[extract32(op, 3, 3)];
    uint32_t value = ctx->r[reg];
    bool take;

    if (!pcp_condition(ctx, op & 7, &take)) {
        return false;
    }
    if (!take) {
        return true;
    }
    switch (op & 0xfe00) {
    case 0x6000: /* ADD */
        ctx->r[reg] = pcp_add(ctx, value, src);
        return true;
    case 0x6200: /* SUB */
        ctx->r[reg] = pcp_sub(ctx, value, src);
        return true;
    case 0x6400: /* COMP */
        pcp_sub(ctx, value, src);
        return true;
    case 0x6800: /* NOT */
        value = ~src;
        break;
    case 0x6a00: /* AND */
        value &= src;
        break;
    case 0x6e00: /* OR */
        value |= src;
        break;
    case 0x7800: /* MOV */
        value = src;
        break;
    default:
        return false;
    }
    ctx->r[reg] = value;
    pcp_result(ctx, value);
    return true;
}

static bool pcp_page_op(PcpContext *ctx, uint16_t op, uint8_t *pram,
                        size_t parameter_size, unsigned offset)
{
    unsigned reg = extract32(op, 6, 3);
    uint32_t value;

    if (offset + 4 > parameter_size) {
        return false;
    }
    value = ldl_le_p(pram + offset);
    switch (op & 0xfe00) {
    case 0x4000: /* ADD.PI */
        ctx->r[reg] = pcp_add(ctx, ctx->r[reg], value);
        return true;
    case 0x4200: /* SUB.PI */
        ctx->r[reg] = pcp_sub(ctx, ctx->r[reg], value);
        return true;
    case 0x4400: /* COMP.PI */
        pcp_sub(ctx, ctx->r[reg], value);
        return true;
    case 0x4a00: /* AND.PI */
        ctx->r[reg] &= value;
        pcp_result(ctx, ctx->r[reg]);
        return true;
    case 0x4c00: /* MSET.PI */
        stl_le_p(pram + offset, value | ctx->r[reg]);
        return true;
    case 0x5200: /* LD.PI */
        ctx->r[reg] = value;
        pcp_result(ctx, value);
        return true;
    case 0x5400: /* ST.PI */
        stl_le_p(pram + offset, ctx->r[reg]);
        return true;
    default:
        return false;
    }
}

static bool pcp_step(PcpContext *ctx, uint16_t op, const uint8_t *code,
                     size_t code_size, uint8_t *pram, size_t parameter_size)
{
    unsigned reg = extract32(op, 6, 3);
    unsigned immediate = op & 0x3f;
    unsigned page_offset = (ctx->r[PCP_R7] & 0xff00u) + immediate * 4;
    unsigned fpi_size = 1u << (extract32(op, 5, 1) | extract32(op, 9, 1) << 1);
    uint32_t addr = ctx->r[reg] + (op & 0x1f);
    uint32_t value;

    if (op == 0) {
        return true;
    }
    if ((op & 0xf800) == 0x0800) { /* COPY */
        return pcp_copy(ctx, op);
    }
    if ((op & 0xfc00) == 0xe000) { /* JL, signed word displacement */
        ctx->pc += 2 * sextract32(op, 0, 10);
        return true;
    }
    if ((op & 0xfc00) == 0xe400 || (op & 0xfc3f) == 0xe800) {
        return pcp_branch(ctx, op, code, code_size);
    }
    if ((op & 0xf807) == 0xf000) { /* JC.I / JC.IA, word offset/address */
        bool take;
        uint32_t target = 2 * (ctx->r[extract32(op, 3, 3)] & 0xffff);

        if (!pcp_condition(ctx, extract32(op, 6, 4), &take)) {
            return false;
        }
        if (take) {
            ctx->pc = (op & 0x0400) ? target : ctx->pc + target;
        }
        return true;
    }
    if ((op & 0xe000) == 0x4000) {
        return pcp_page_op(ctx, op, pram, parameter_size, page_offset);
    }
    if ((op & 0xe000) == 0x6000) {
        return pcp_register_op(ctx, op);
    }
    if ((op & 0xfc3f) == 0x9000) { /* LDL.IL / LDL.IU */
        if (ctx->pc + 2 > code_size) {
            return false;
        }
        value = lduw_le_p(code + ctx->pc);
        ctx->pc += 2;
        ctx->r[reg] = deposit32(ctx->r[reg], (op & 0x0200) ? 0 : 16, 16, value);
        return true;
    }

    switch (op & 0xfe00) {
    case 0x8000: /* ADD.I */
        ctx->r[reg] = pcp_add(ctx, ctx->r[reg], immediate);
        return true;
    case 0x8200: /* SUB.I */
        ctx->r[reg] = pcp_sub(ctx, ctx->r[reg], immediate);
        return true;
    case 0x8400: /* COMP.I */
        pcp_sub(ctx, ctx->r[reg], immediate);
        return true;
    case 0x8a00: /* SHL */
        if (immediate != 1 && immediate != 2 &&
            immediate != 4 && immediate != 8) {
            return false;
        }
        ctx->r[reg] <<= immediate;
        pcp_result(ctx, ctx->r[reg]);
        return true;
    case 0x9400: /* SET */
    case 0x9600: /* CLR */
        if (immediate >= 32) {
            return false;
        }
        ctx->r[reg] = deposit32(ctx->r[reg], immediate, 1, !(op & 0x0200));
        return true;
    case 0x9800: /* LD.I */
        ctx->r[reg] = immediate;
        pcp_result(ctx, immediate);
        return true;
    case 0x9c00: /* EXB: copy the selected bit to carry */
        if (!(op & 0x20)) {
            return false;
        }
        ctx->carry = extract32(ctx->r[reg], op & 31, 1);
        return true;
    }

    if ((op & 0xfe04) == 0x3200 || (op & 0xfe04) == 0x3400) {
        unsigned size = 1u << (op & 3);

        addr = ctx->r[extract32(op, 3, 3)];
        if (size > 4) {
            return false;
        }
        if ((op & 0xfe00) == 0x3400) { /* ST.F */
            return fpi_write(addr, size, ctx->r[reg]);
        }
        /* LD.F */
        if (!fpi_read(addr, size, &ctx->r[reg])) {
            return false;
        }
        pcp_result(ctx, ctx->r[reg]);
        return true;
    }
    if (fpi_size > 4) {
        return false;
    }
    switch (op & 0xfc00) {
    case 0xac00: /* SET.F [Rn], bit */
    case 0xb000: /* CLR.F [Rn], bit */
        addr = ctx->r[reg];
        return (op & 31) < fpi_size * 8 && fpi_read(addr, fpi_size, &value) &&
            fpi_write(addr, fpi_size, deposit32(value, op & 31, 1,
                                                (op & 0xfc00) == 0xac00));
    case 0xb400: /* LD.IF R0, [Rn + immediate] */
        if (!fpi_read(addr, fpi_size, &ctx->r[PCP_R0])) {
            return false;
        }
        pcp_result(ctx, ctx->r[PCP_R0]);
        return true;
    case 0xb800: /* ST.IF [Rn + immediate], R0 */
        return fpi_write(addr, fpi_size, ctx->r[PCP_R0]);
    default:
        return false;
    }
}

bool mevd17_pcp_service(unsigned channel, const uint8_t *code, size_t code_size,
                        uint8_t *pram, size_t parameter_size)
{
    PcpContext ctx = {0};
    unsigned context_offset = channel * PCP_CONTEXT_BYTES;
    uint8_t *context;

    if (context_offset + PCP_CONTEXT_BYTES > parameter_size) {
        return false;
    }
    context = pram + context_offset;
    for (unsigned reg = 0; reg < 8; reg++) {
        ctx.r[reg] = ldl_le_p(context + (7 - reg) * 4);
    }
    ctx.pc = (ctx.r[PCP_R7] >> 16) * 2;
    for (unsigned step = 0; step < PCP_MAX_INSTRUCTIONS; step++) {
        uint32_t pc = ctx.pc;
        uint16_t op;

        if (pc + 2 > code_size) {
            error_report("MEVD17.2.G: PCP channel %u PC 0x%04x is outside CMEM",
                         channel, pc);
            return false;
        }
        op = lduw_le_p(code + pc);
        ctx.pc += 2;
        if (op == 0x1100) { /* Unconditional EXIT with EP = 1. */
            ctx.r[PCP_R7] = deposit32(ctx.r[PCP_R7], 16, 16, ctx.pc / 2);
            for (unsigned reg = 0; reg < 8; reg++) {
                stl_le_p(context + (7 - reg) * 4, ctx.r[reg]);
            }
            return true;
        }
        if (!pcp_step(&ctx, op, code, code_size, pram, parameter_size)) {
            error_report("MEVD17.2.G: PCP channel %u stopped at CMEM+0x%04x"
                         " (opcode 0x%04x)", channel, pc, op);
            return false;
        }
    }
    error_report("MEVD17.2.G: PCP channel %u exceeded its instruction limit",
                 channel);
    return false;
}
