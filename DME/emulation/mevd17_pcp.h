/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef MEVD17_PCP_H
#define MEVD17_PCP_H

/* Execute the PCP2 instruction subset used by the startup channels. */
bool mevd17_pcp_service(unsigned channel, const uint8_t *code, size_t code_size,
                        uint8_t *parameter_ram, size_t parameter_size);

#endif
