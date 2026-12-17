/* QEMU TCG plugin: log guest memory accesses that fall in a vaddr range,
 * with the accessing instruction PC. Used to find who owns the SETS RAM
 * cluster (K-S2 ~0x41060000) and with what field offsets. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <glib.h>
#include <qemu-plugin.h>

QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;

static uint64_t LO = 0x41060000ULL;
static uint64_t HI = 0x41063000ULL;

static void mem_cb(unsigned int cpu_index, qemu_plugin_meminfo_t info,
                   uint64_t vaddr, void *udata)
{
    if (vaddr < LO || vaddr >= HI) {
        return;
    }
    uint64_t pc = (uint64_t)(uintptr_t)udata;
    unsigned sz = 1u << qemu_plugin_mem_size_shift(info);
    const char *op = qemu_plugin_mem_is_store(info) ? "WR" : "RD";
    g_autofree char *s = g_strdup_printf(
        "%s off=0x%04" PRIx64 " va=0x%08" PRIx64 " sz=%u pc=0x%08" PRIx64 "\n",
        op, vaddr - LO, vaddr, sz, pc);
    qemu_plugin_outs(s);
}

static void tb_trans(qemu_plugin_id_t id, struct qemu_plugin_tb *tb)
{
    size_t n = qemu_plugin_tb_n_insns(tb);
    for (size_t i = 0; i < n; i++) {
        struct qemu_plugin_insn *insn = qemu_plugin_tb_get_insn(tb, i);
        uint64_t va = qemu_plugin_insn_vaddr(insn);
        qemu_plugin_register_vcpu_mem_cb(insn, mem_cb,
                                         QEMU_PLUGIN_CB_NO_REGS,
                                         QEMU_PLUGIN_MEM_RW,
                                         (void *)(uintptr_t)va);
    }
}

QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id,
                                           const qemu_info_t *info,
                                           int argc, char **argv)
{
    for (int i = 0; i < argc; i++) {
        if (g_str_has_prefix(argv[i], "lo=")) {
            LO = g_ascii_strtoull(argv[i] + 3, NULL, 0);
        } else if (g_str_has_prefix(argv[i], "hi=")) {
            HI = g_ascii_strtoull(argv[i] + 3, NULL, 0);
        }
    }
    qemu_plugin_register_vcpu_tb_trans_cb(id, tb_trans);
    return 0;
}
