/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Minimal TC1797 board for offline S55 MEVD17.2.G application startup. */

#include "qemu/osdep.h"
#include "qemu/bswap.h"
#include "qemu/cutils.h"
#include "qemu/error-report.h"
#include "qemu/host-utils.h"
#include "qemu/timer.h"
#include "qemu/units.h"
#include "qapi/error.h"
#include "cpu.h"
#include "hw/boards.h"
#include "hw/loader.h"
#include "system/address-spaces.h"
#include "system/reset.h"
#include "system/runstate.h"
#include "mevd17_pcp.h"

#define PFLASH_BASE 0x80000000u
#define PFLASH_SIZE (4 * MiB)
#define DESCRIPTOR_START 0x14000u
#define DESCRIPTOR_END 0x20000u
#define APPLICATION_ENTRY 0x80116010u
#define APPLICATION_ENTRY_OFFSET 0x200a0u
#define APPLICATION_STACK 0xd0018aa8u
#define PERIPHERAL_BASE 0xf0000000u
#define PERIPHERAL_SIZE (256 * MiB)
#define STM_TICKS_PER_MS 90000u
#define FPI_CLOCK_HZ (STM_TICKS_PER_MS * 1000u)

enum {
    STM_TIM0 = 0x210,
    STM_CAP = 0x22c,
    SCU_SWRSTCON = 0x560,
    WDT_CON0 = 0x5f0,
    MSC0_ISR = 0x844,
    MSC1_ISR = 0x944,
    ADC0_GLOBSTR = 0x101038,
    ADC1_GLOBSTR = 0x101438,
    ADC2_GLOBSTR = 0x101838,
    GPTA0_CLC = 0x1800,
    GPTA0_FDR = 0x180c,
    GPTA0_SRSC1 = 0x1818,
    GPTA0_SRSS1 = 0x181c,
    GPTA0_GTCTR0 = 0x18e0,
    GPTA0_GTTIM0 = 0x18e8,
    GPTA0_GTCCTR30 = 0x19f0,
    GPTA0_GTCXR30 = 0x19f4,
    GPTA0_SRC_COMPARE = 0x1fa8,
    GPTA0_SRC_INIT = 0x1fac,
    GPTA0_SRC_TIMER = 0x1fec,
    GPTA0_SRC_CAPTURE = 0x1ff0,
    ADC0_SRC0 = 0x1013fc,
    ADC0_SRC3 = 0x1013f0,
    ADC0_SRC4 = 0x1013ec,
    PMI_CON1 = 0x87ffd14,
    SSC0_BASE = 0x100100,
    SSC1_BASE = 0x100200,
    SSC_CON = 0x10,
    SSC_BR = 0x14,
    SSC_TB = 0x20,
    SSC_RB = 0x24,
    SSC_STAT = 0x28,
    SSC_TSRC = 0xf4,
    SSC_RSRC = 0xf8,
    SSC_ESRC = 0xfc,
    SSC_WIDTH_MASK = 0xf,
    SSC_ENABLE = 1u << 15,
    SSC_BUSY = 1u << 12,
    PCP_CS = 0x043f10,
    PCP_ENABLE = 1u,
    SRC_PRIORITY = 0xff,
    SRC_TOS_PCP = 1u << 10,
    SRC_ENABLE = 1u << 12,
    SRC_PENDING = 1u << 13,
    SRC_CLEAR = 1u << 14,
    SRC_SET = 1u << 15,
};

#define GPTA0_COUNTER_MASK 0x00ffffffu
#define GPTA0_GT0_FREE_RUNNING 0x6eu
#define GPTA0_GTC30_COMPARE_GT0 0x40au
#define GPTA0_GTC30_REQUEST (1u << 30)

static const uint32_t routed_sources[] = {
    SSC0_BASE + SSC_TSRC, SSC0_BASE + SSC_RSRC, SSC0_BASE + SSC_ESRC,
    SSC1_BASE + SSC_TSRC, SSC1_BASE + SSC_RSRC, SSC1_BASE + SSC_ESRC,
    GPTA0_SRC_COMPARE, GPTA0_SRC_INIT, GPTA0_SRC_TIMER, GPTA0_SRC_CAPTURE,
    ADC0_SRC0, ADC0_SRC3, ADC0_SRC4,
};

/* Configuration register readback for the startup fixture. */
static const struct {
    uint32_t first;
    uint32_t end;
} register_blocks[] = {
    {0x000100, 0x000300},   /* SBCU, STM */
    {0x000500, 0x000700},   /* SCU, WDT */
    {0x000800, 0x003000},   /* MSC, ASC, ports 0–11, GPTA, LTCA */
    {0x003c00, 0x003f00},   /* DMA */
    {0x004000, 0x008000},   /* MultiCAN */
    {0x010000, 0x018000},   /* ERAY */
    {0x043f00, 0x044000},   /* PCP control */
    {0x100100, 0x100300},   /* SSC0–1 */
    {0x100400, 0x100600},   /* FADC */
    {0x101000, 0x101c00},   /* ADC0–2 */
    {0x10c200, 0x10c300},   /* MCHK */
    {0x300000, 0x300500},   /* Ports 12–16 */
    {0x7e0ff00, 0x7e10000}, /* CPU service requests */
    {0x8000000, 0x8000400}, /* EBU */
    {0x8002000, 0x8002100}, /* Flash bank 0 control */
    {0x8004000, 0x8004100}, /* Flash bank 1 control */
    {0x87ffb00, 0x87fff00}, /* OVC, DMI, PMI, LBCU */
};

#define TYPE_MEVD17_BOARD MACHINE_TYPE_NAME("mevd17-2g")
OBJECT_DECLARE_SIMPLE_TYPE(Mevd17Board, MEVD17_BOARD)

typedef struct Mevd17Ssc {
    Mevd17Board *board;
    QEMUTimer frame_timer;
    uint32_t base;
    unsigned frame_bits;
    bool buffered;
} Mevd17Ssc;

struct Mevd17Board {
    MachineState parent_obj;

    char *descriptor_source;
    TriCoreCPU *cpu;
    MemoryRegion pflash;
    MemoryRegion pflash_uncached;
    MemoryRegion ldram;
    MemoryRegion spram;
    MemoryRegion spram_local;
    MemoryRegion ovram;
    MemoryRegion ovram_cached;
    MemoryRegion pcp_data;
    MemoryRegion pcp_code;
    MemoryRegion peripheral;
    GHashTable *registers;
    int64_t stm_epoch_ns;
    uint32_t stm_capture;
    uint32_t cpu_irq_source;
    Mevd17Ssc ssc[2];
    QEMUTimer pcp_timer;
    QEMUTimer gpta0_compare_timer;
    int64_t gpta0_epoch_ns;
};

static G_NORETURN void unsupported_access(Mevd17Board *board, hwaddr address,
                                          unsigned size, const char *operation)
{
    error_report("MEVD17.2.G: unsupported %s at 0x%08" HWADDR_PRIx
                 " (%u bytes, PC 0x%08x)", operation, address, size,
                 board->cpu->env.PC);
    exit(EXIT_FAILURE);
}

static bool supported_register(hwaddr offset)
{
    for (size_t i = 0; i < G_N_ELEMENTS(register_blocks); i++) {
        if (offset >= register_blocks[i].first &&
            offset < register_blocks[i].end) {
            return true;
        }
    }
    return false;
}

static uint32_t register_get(Mevd17Board *board, hwaddr offset)
{
    return GPOINTER_TO_UINT(g_hash_table_lookup(board->registers,
                                               GUINT_TO_POINTER(offset)));
}

static void register_set(Mevd17Board *board, hwaddr offset, uint32_t value)
{
    g_hash_table_insert(board->registers, GUINT_TO_POINTER(offset),
                        GUINT_TO_POINTER(value));
}

static bool is_routed_source(hwaddr offset)
{
    for (size_t i = 0; i < G_N_ELEMENTS(routed_sources); i++) {
        if (offset == routed_sources[i]) {
            return true;
        }
    }
    return false;
}

static uint32_t pending_source(Mevd17Board *board, bool for_pcp)
{
    uint32_t source = 0;
    unsigned priority = 0;
    uint32_t route = for_pcp ? SRC_TOS_PCP : 0;

    for (size_t i = 0; i < G_N_ELEMENTS(routed_sources); i++) {
        uint32_t offset = routed_sources[i];
        uint32_t value = register_get(board, offset);
        unsigned request = value & SRC_PRIORITY;

        if ((value & (SRC_ENABLE | SRC_PENDING | SRC_TOS_PCP)) ==
            (SRC_ENABLE | SRC_PENDING | route) && request > priority) {
            source = offset;
            priority = request;
        }
    }
    return source;
}

static void update_service_requests(Mevd17Board *board)
{
    unsigned priority;

    board->cpu_irq_source = pending_source(board, false);
    priority = register_get(board, board->cpu_irq_source) & SRC_PRIORITY;
    tricore_cpu_set_irq(board->cpu, priority);
    if ((register_get(board, PCP_CS) & PCP_ENABLE) &&
        pending_source(board, true) && !timer_pending(&board->pcp_timer)) {
        timer_mod(&board->pcp_timer, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + 1);
    }
}

static void service_pcp_request(void *opaque)
{
    Mevd17Board *board = opaque;
    uint32_t source = pending_source(board, true);
    uint32_t value = register_get(board, source);
    unsigned channel = value & SRC_PRIORITY;
    const uint8_t *code = memory_region_get_ram_ptr(&board->pcp_code);
    uint8_t *data = memory_region_get_ram_ptr(&board->pcp_data);

    if (!source || !(register_get(board, PCP_CS) & PCP_ENABLE)) {
        return;
    }
    register_set(board, source, value & ~SRC_PENDING);
    if (!mevd17_pcp_service(channel, code, 32 * KiB, data, 16 * KiB)) {
        exit(EXIT_FAILURE);
    }
    update_service_requests(board);
}

static void service_irq_ack(void *opaque, unsigned priority)
{
    Mevd17Board *board = opaque;
    uint32_t source = board->cpu_irq_source;
    uint32_t value = register_get(board, source);

    assert(source && priority == (value & SRC_PRIORITY));
    register_set(board, source, value & ~SRC_PENDING);
    update_service_requests(board);
}

static void write_service_request(Mevd17Board *board, hwaddr offset,
                                  uint32_t value)
{
    uint32_t pending = register_get(board, offset) & SRC_PENDING;

    if (value & SRC_CLEAR) {
        pending = 0;
    }
    if (value & SRC_SET) {
        pending = SRC_PENDING;
    }
    value &= ~(SRC_PENDING | SRC_CLEAR | SRC_SET);
    register_set(board, offset, value | pending);
    update_service_requests(board);
}

static uint32_t gpta0_rate(Mevd17Board *board)
{
    uint32_t fdr = register_get(board, GPTA0_FDR);
    unsigned step = extract32(fdr, 0, 10);

    if ((register_get(board, GPTA0_CLC) & 1) ||
        register_get(board, GPTA0_GTCTR0) != GPTA0_GT0_FREE_RUNNING) {
        return 0;
    }
    switch (extract32(fdr, 14, 2)) {
    case 1: /* Normal divider. */
        return FPI_CLOCK_HZ / (1024 - step);
    case 2: /* Fractional divider. */
        return muldiv64(FPI_CLOCK_HZ, step, 1024);
    default:
        return 0;
    }
}

static uint32_t gpta0_counter(Mevd17Board *board, int64_t now, uint32_t rate)
{
    uint64_t ticks = muldiv64(now - board->gpta0_epoch_ns, rate,
                             NANOSECONDS_PER_SECOND);

    return (register_get(board, GPTA0_GTTIM0) + ticks) & GPTA0_COUNTER_MASK;
}

static void gpta0_schedule_compare(Mevd17Board *board)
{
    int64_t now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    uint32_t rate = gpta0_rate(board);
    uint32_t match = register_get(board, GPTA0_GTCXR30);
    uint32_t counter = gpta0_counter(board, now, rate);
    uint32_t remaining = (match - counter) & GPTA0_COUNTER_MASK;
    uint64_t phase, delay;

    if (!rate ||
        register_get(board, GPTA0_GTCCTR30) != GPTA0_GTC30_COMPARE_GT0) {
        timer_del(&board->gpta0_compare_timer);
        return;
    }
    if (!remaining) {
        remaining = GPTA0_COUNTER_MASK + 1;
    }
    /* Preserve the fractional tick phase to avoid an early match. */
    phase = (now - board->gpta0_epoch_ns) % NANOSECONDS_PER_SECOND;
    phase = (phase * rate) % NANOSECONDS_PER_SECOND;
    delay = DIV_ROUND_UP((uint64_t)remaining * NANOSECONDS_PER_SECOND - phase,
                         rate);
    timer_mod(&board->gpta0_compare_timer, now + delay);
}

static void gpta0_raise_compare(Mevd17Board *board)
{
    uint32_t src = register_get(board, GPTA0_SRC_COMPARE);

    register_set(board, GPTA0_SRC_COMPARE, src | SRC_PENDING);
    update_service_requests(board);
}

static void gpta0_compare_match(void *opaque)
{
    Mevd17Board *board = opaque;
    uint32_t status = register_get(board, GPTA0_SRSS1);

    register_set(board, GPTA0_SRSS1, status | GPTA0_GTC30_REQUEST);
    gpta0_raise_compare(board);
    gpta0_schedule_compare(board);
}

static bool gpta0_write(Mevd17Board *board, hwaddr offset, uint32_t value,
                        uint32_t lanes)
{
    int64_t now;

    switch (offset) {
    case GPTA0_CLC:
    case GPTA0_FDR:
    case GPTA0_GTCTR0:
        now = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        register_set(board, GPTA0_GTTIM0, gpta0_counter(board, now,
                                                       gpta0_rate(board)));
        board->gpta0_epoch_ns = now;
        break;
    case GPTA0_GTTIM0:
        board->gpta0_epoch_ns = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
        value &= GPTA0_COUNTER_MASK;
        break;
    case GPTA0_GTCCTR30:
    case GPTA0_GTCXR30:
        break;
    case GPTA0_SRSC1:
        register_set(board, GPTA0_SRSS1,
                     register_get(board, GPTA0_SRSS1) & ~lanes);
        return true;
    case GPTA0_SRSS1:
        register_set(board, GPTA0_SRSS1,
                     register_get(board, GPTA0_SRSS1) | lanes);
        if (lanes & GPTA0_GTC30_REQUEST) {
            gpta0_raise_compare(board);
        }
        return true;
    default:
        return false;
    }
    register_set(board, offset, value);
    gpta0_schedule_compare(board);
    return true;
}

static void start_ssc_frame(Mevd17Ssc *ssc)
{
    Mevd17Board *board = ssc->board;
    uint32_t base = ssc->base;
    uint32_t divider = 2 * ((register_get(board, base + SSC_BR) & 0xffff) + 1);
    uint32_t con = register_get(board, base + SSC_CON);
    uint64_t frame_ns;

    ssc->frame_bits = (con & SSC_WIDTH_MASK) + 1;
    frame_ns = muldiv64(divider * ssc->frame_bits, 1000000, STM_TICKS_PER_MS);
    timer_mod(&ssc->frame_timer,
              qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) + frame_ns);
    ssc->buffered = false;
    /* The holding register is empty once the word moves to the shifter. */
    register_set(board, base + SSC_TSRC,
                 register_get(board, base + SSC_TSRC) | SRC_PENDING);
}

static void complete_ssc_frame(void *opaque)
{
    Mevd17Ssc *ssc = opaque;
    Mevd17Board *board = ssc->board;
    uint32_t base = ssc->base;

    /* No serial peer is attached. Sample an idle-high input for this frame. */
    register_set(board, base + SSC_RB, MAKE_64BIT_MASK(0, ssc->frame_bits));
    register_set(board, base + SSC_RSRC,
                 register_get(board, base + SSC_RSRC) | SRC_PENDING);
    if (ssc->buffered) {
        start_ssc_frame(ssc);
    }
    update_service_requests(board);
}

static void ssc_write_buffer(Mevd17Ssc *ssc)
{
    if (!(register_get(ssc->board, ssc->base + SSC_CON) & SSC_ENABLE)) {
        return;
    }
    ssc->buffered = true;
    if (!timer_pending(&ssc->frame_timer)) {
        start_ssc_frame(ssc);
        update_service_requests(ssc->board);
    }
}

static uint32_t peripheral_register(Mevd17Board *board, hwaddr offset)
{
    uint64_t ticks;

    switch (offset) {
    case STM_TIM0:
        ticks = muldiv64(qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL) -
                         board->stm_epoch_ns, STM_TICKS_PER_MS, 1000000);
        board->stm_capture = ticks >> 32;
        return ticks;
    case STM_CAP:
        return board->stm_capture;
    case GPTA0_GTTIM0:
        return gpta0_counter(board, qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL),
                             gpta0_rate(board));
    case GPTA0_SRSC1:
        return register_get(board, GPTA0_SRSS1);
    case PMI_CON1:
        /* There are no simulated caches; invalidation completes immediately. */
        return 0;
    case MSC0_ISR:
    case MSC1_ISR:
        /* Idle transmitter in the fixture; no incoming frames. */
        return 1;
    case SSC0_BASE + SSC_STAT:
        return timer_pending(&board->ssc[0].frame_timer) ? SSC_BUSY : 0;
    case SSC1_BASE + SSC_STAT:
        return timer_pending(&board->ssc[1].frame_timer) ? SSC_BUSY : 0;
    case ADC0_GLOBSTR:
    case ADC1_GLOBSTR:
    case ADC2_GLOBSTR:
        /* Reflect power selection from GLOBCTR and finish calibration. */
        return register_get(board, offset - 8) & 0x300;
    default:
        return register_get(board, offset);
    }
}

static uint64_t peripheral_read(void *opaque, hwaddr offset, unsigned size)
{
    Mevd17Board *board = opaque;
    hwaddr aligned = offset & ~3;

    if (!supported_register(aligned) || (offset & 3) + size > 4) {
        unsupported_access(board, PERIPHERAL_BASE + offset, size, "read");
    }
    return extract32(peripheral_register(board, aligned), (offset & 3) * 8,
                     size * 8);
}

static void peripheral_write(void *opaque, hwaddr offset, uint64_t value,
                             unsigned size)
{
    Mevd17Board *board = opaque;
    hwaddr aligned = offset & ~3;
    uint32_t lanes, old_value;

    if (!supported_register(aligned) || (offset & 3) + size > 4) {
        unsupported_access(board, PERIPHERAL_BASE + offset, size, "write");
    }
    lanes = deposit32(0, (offset & 3) * 8, size * 8, value);
    old_value = aligned == GPTA0_GTTIM0 ? peripheral_register(board, aligned)
                                      : register_get(board, aligned);
    value = deposit32(old_value, (offset & 3) * 8, size * 8, value);
    if (is_routed_source(aligned)) {
        write_service_request(board, aligned, value);
        return;
    }
    if (gpta0_write(board, aligned, value, lanes)) {
        return;
    }
    register_set(board, aligned, value);
    for (size_t i = 0; i < G_N_ELEMENTS(board->ssc); i++) {
        Mevd17Ssc *ssc = &board->ssc[i];

        if (aligned == ssc->base + SSC_TB) {
            ssc_write_buffer(ssc);
        } else if (aligned == ssc->base + SSC_CON && !(value & SSC_ENABLE)) {
            timer_del(&ssc->frame_timer);
            ssc->buffered = false;
        }
    }
    if (aligned == SCU_SWRSTCON && (value & 2)) {
        qemu_system_reset_request(SHUTDOWN_CAUSE_GUEST_RESET);
    } else if (aligned == PCP_CS) {
        update_service_requests(board);
    }
}

static const MemoryRegionOps peripheral_ops = {
    .read = peripheral_read,
    .write = peripheral_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 4 },
    .impl = { .min_access_size = 1, .max_access_size = 4 },
};

static void application_reset(void *opaque)
{
    Mevd17Board *board = opaque;

    timer_del(&board->pcp_timer);
    timer_del(&board->gpta0_compare_timer);
    for (size_t i = 0; i < G_N_ELEMENTS(board->ssc); i++) {
        timer_del(&board->ssc[i].frame_timer);
        board->ssc[i].buffered = false;
    }
    g_hash_table_remove_all(board->registers);
    update_service_requests(board);
    register_set(board, WDT_CON0, 3);
    board->stm_epoch_ns = qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL);
    board->gpta0_epoch_ns = board->stm_epoch_ns;
    board->stm_capture = 0;
    /* Type 16 slot 4 points here; the stock app checks 90,000 ticks/ms. */
    stl_le_p(memory_region_get_ram_ptr(&board->spram), STM_TICKS_PER_MS);
    /* Calls before 0x801160f4 need an inherited stack. Use the app's top. */
    board->cpu->env.gpr_a[10] = APPLICATION_STACK;
    cpu_set_pc(CPU(board->cpu), APPLICATION_ENTRY);
}

static GMappedFile *map_pflash(const char *path)
{
    g_autoptr(GError) error = NULL;
    GMappedFile *file;

    file = g_mapped_file_new(path, false, &error);
    if (!file) {
        error_report("%s", error->message);
        exit(EXIT_FAILURE);
    }
    if (g_mapped_file_get_length(file) != PFLASH_SIZE) {
        error_report("MEVD17.2.G: %s must be a 4 MiB raw PFlash image", path);
        exit(EXIT_FAILURE);
    }
    return file;
}

static void load_pflash(Mevd17Board *board, const char *path)
{
    g_autoptr(GMappedFile) base = NULL;
    g_autoptr(GMappedFile) source = NULL;
    g_autofree uint8_t *image = NULL;
    const uint8_t *descriptors;
    size_t descriptor_size = DESCRIPTOR_END - DESCRIPTOR_START;

    if (!path) {
        error_report("MEVD17.2.G: -bios must supply a 4 MiB raw PFlash image");
        exit(EXIT_FAILURE);
    }
    base = map_pflash(path);
    image = g_memdup2(g_mapped_file_get_contents(base), PFLASH_SIZE);
    if (ldl_le_p(image + APPLICATION_ENTRY_OFFSET) != APPLICATION_ENTRY) {
        error_report("MEVD17.2.G: unexpected application entry in %s", path);
        exit(EXIT_FAILURE);
    }

    if (board->descriptor_source) {
        source = map_pflash(board->descriptor_source);
        descriptors = (const uint8_t *)g_mapped_file_get_contents(source);
        /* Match the boot code and both program payloads before copying. */
        if (memcmp(image, descriptors, 0x10000) ||
            memcmp(image + 0x20000, descriptors + 0x20000, 0x15fc00) ||
            memcmp(image + 0x220000, descriptors + 0x220000, 0x1dfc00)) {
            error_report("MEVD17.2.G: descriptor source uses a different boot"
                         " or program payload");
            exit(EXIT_FAILURE);
        }
        if (!buffer_is_zero(image + DESCRIPTOR_START, descriptor_size) ||
            descriptors[0x18000] != 16) {
            error_report("MEVD17.2.G: expected an empty base descriptor region"
                         " and a type-16 source table");
            exit(EXIT_FAILURE);
        }
        memcpy(image + DESCRIPTOR_START, descriptors + DESCRIPTOR_START,
               descriptor_size);
    }
    if (image[0x18000] != 16) {
        error_report("MEVD17.2.G: missing type-16 startup table;"
                     " provide a matching descriptor-source");
        exit(EXIT_FAILURE);
    }
    rom_add_blob_fixed("mevd17-pflash", image, PFLASH_SIZE, PFLASH_BASE);
}

static void mevd17_2g_init(MachineState *machine)
{
    Mevd17Board *board = MEVD17_BOARD(machine);
    MemoryRegion *memory = get_system_memory();
    Object *owner = OBJECT(machine);

    board->registers = g_hash_table_new(g_direct_hash, g_direct_equal);
    board->cpu = TRICORE_CPU(cpu_create(machine->cpu_type));
    board->cpu->irq_ack = service_irq_ack;
    board->cpu->irq_opaque = board;
    timer_init_ns(&board->pcp_timer, QEMU_CLOCK_VIRTUAL,
                  service_pcp_request, board);
    timer_init_ns(&board->gpta0_compare_timer, QEMU_CLOCK_VIRTUAL,
                  gpta0_compare_match, board);
    for (size_t i = 0; i < G_N_ELEMENTS(board->ssc); i++) {
        Mevd17Ssc *ssc = &board->ssc[i];

        ssc->board = board;
        ssc->base = SSC0_BASE + i * (SSC1_BASE - SSC0_BASE);
        timer_init_ns(&ssc->frame_timer, QEMU_CLOCK_VIRTUAL,
                      complete_ssc_frame, ssc);
    }
    memory_region_init_rom(&board->pflash, NULL, "mevd17.pflash", PFLASH_SIZE,
                           &error_fatal);
    memory_region_add_subregion(memory, PFLASH_BASE, &board->pflash);
    memory_region_init_alias(&board->pflash_uncached, owner,
                             "mevd17.pflash-uncached", &board->pflash,
                             0, PFLASH_SIZE);
    memory_region_add_subregion(memory, 0xa0000000, &board->pflash_uncached);

    memory_region_init_ram(&board->ldram, NULL, "mevd17.ldram", 124 * KiB,
                           &error_fatal);
    memory_region_add_subregion(memory, 0xd0000000, &board->ldram);
    /* Use the 40 KiB window the firmware tests with cache disabled. */
    memory_region_init_ram(&board->spram, NULL, "mevd17.spram", 40 * KiB,
                           &error_fatal);
    memory_region_add_subregion(memory, 0xd4000000, &board->spram);
    memory_region_init_alias(&board->spram_local, owner, "mevd17.spram-local",
                             &board->spram, 0, 40 * KiB);
    memory_region_add_subregion(memory, 0xc0000000, &board->spram_local);
    memory_region_init_ram(&board->ovram, NULL, "mevd17.ovram", 8 * KiB,
                           &error_fatal);
    memory_region_add_subregion(memory, 0xafe80000, &board->ovram);
    memory_region_init_alias(&board->ovram_cached, owner, "mevd17.ovram-cached",
                             &board->ovram, 0, 8 * KiB);
    memory_region_add_subregion(memory, 0x8fe80000, &board->ovram_cached);
    memory_region_init_ram(&board->pcp_data, NULL, "mevd17.pcp-data", 16 * KiB,
                           &error_fatal);
    memory_region_add_subregion(memory, 0xf0050000, &board->pcp_data);
    memory_region_init_ram(&board->pcp_code, NULL, "mevd17.pcp-code", 32 * KiB,
                           &error_fatal);
    memory_region_add_subregion(memory, 0xf0060000, &board->pcp_code);

    memory_region_init_io(&board->peripheral, owner, &peripheral_ops, board,
                          "mevd17.peripheral", PERIPHERAL_SIZE);
    memory_region_add_subregion_overlap(memory, PERIPHERAL_BASE,
                                        &board->peripheral, -1);

    load_pflash(board, machine->firmware);
    qemu_register_reset(application_reset, board);
}

static char *descriptor_source_get(Object *obj, Error **errp)
{
    return g_strdup(MEVD17_BOARD(obj)->descriptor_source);
}

static void descriptor_source_set(Object *obj, const char *value, Error **errp)
{
    Mevd17Board *board = MEVD17_BOARD(obj);

    g_free(board->descriptor_source);
    board->descriptor_source = g_strdup(value);
}

static void mevd17_2g_finalize(Object *obj)
{
    Mevd17Board *board = MEVD17_BOARD(obj);

    if (board->registers) {
        qemu_unregister_reset(application_reset, board);
        timer_del(&board->pcp_timer);
        timer_del(&board->gpta0_compare_timer);
        for (size_t i = 0; i < G_N_ELEMENTS(board->ssc); i++) {
            timer_del(&board->ssc[i].frame_timer);
        }
        g_hash_table_unref(board->registers);
    }
    g_free(board->descriptor_source);
}

static void mevd17_2g_class_init(ObjectClass *oc, const void *data)
{
    static const char * const cpu_types[] = {
        TRICORE_CPU_TYPE_NAME("tc1797"), NULL,
    };
    MachineClass *mc = MACHINE_CLASS(oc);

    mc->desc = "BMW S55 MEVD17.2.G TC1797 application-startup board";
    mc->init = mevd17_2g_init;
    mc->default_cpu_type = cpu_types[0];
    mc->valid_cpu_types = cpu_types;
    mc->max_cpus = 1;

    object_class_property_add_str(oc, "descriptor-source",
                                  descriptor_source_get, descriptor_source_set);
    object_class_property_set_description(oc, "descriptor-source",
        "4 MiB reference image supplying the missing startup descriptors");
}

static const TypeInfo mevd17_2g_type = {
    .name = TYPE_MEVD17_BOARD,
    .parent = TYPE_MACHINE,
    .instance_size = sizeof(Mevd17Board),
    .instance_finalize = mevd17_2g_finalize,
    .class_init = mevd17_2g_class_init,
};

static void mevd17_2g_register_types(void)
{
    type_register_static(&mevd17_2g_type);
}

type_init(mevd17_2g_register_types)
