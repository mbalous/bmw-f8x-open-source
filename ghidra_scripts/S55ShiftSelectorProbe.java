import java.util.HexFormat;

import ghidra.app.emulator.EmulatorHelper;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.pcode.memstate.MemoryFaultHandler;

public class S55ShiftSelectorProbe extends GhidraScript {
    private static final long RAM = 0xd0008e00L;
    private static final long INPUT = RAM - 0x2000;

    private record Layout(long classify, long classified, long select, long selected, long dispatch,
            int modeStatus, int qualifierStatus, int qualifierEnable, int hold, int selector, int encoded,
            long flag, long qualifierGate, long shiftGate, long firstTable, long firstTimer, long zeroCall) {}

    private static final Layout STOCK = new Layout(
        0x802d1908L, 0x802d19acL, 0x802d0000L, 0x802d0032L, 0x802d011cL,
        -359, -3064, 0x4b9, -403, -407, -3233, 0xd000bc9dL,
        0x801a9102L, 0x801a8aa6L, 0x801a8810L, 0x801888b2L, 0x802d0142L);
    private static final Layout CAPTURED = new Layout(
        0x802d15daL, 0x802d167eL, 0x802cfcecL, 0x802cfd1eL, 0x802cfe08L,
        -375, -3080, 0x4a9, -419, -423, -3249, 0xd000bc7bL,
        0x801a90c6L, 0x801a8a6aL, 0x801a87d4L, 0x8018888eL, 0x802cfe2eL);

    @Override
    public void run() throws Exception {
        if (!"tricore:LE:32:default".equals(currentProgram.getLanguageID().toString())) {
            throw new IllegalStateException("Expected TriCore little-endian");
        }
        Layout build = matches(0x802cfe26L, "d944a628d9ff90286dfd98b5") ? CAPTURED : STOCK;
        if (build == STOCK && !matches(0x802d013aL, "d944a238d9ffb4286dfd98b5")) {
            throw new IllegalStateException("Unrecognized shift code");
        }
        int cases = 0;
        for (int result = 0; result <= 2; result++) {
            for (int bit = 0; bit <= 1; bit++) {
                for (int qualifier = 0; qualifier <= 1; qualifier++) {
                    for (int retained : new int[] {-1, 0, 1, 2, 255}) {
                        probe(build, result, bit, qualifier, retained);
                        cases++;
                    }
                }
            }
        }
        println("S55 shift replay passed: " + cases + " cases, " + (build == STOCK ? "stock" : "captured"));
    }

    private void probe(Layout l, int result, int bit, int qualifier, int retained) throws Exception {
        EmulatorHelper emu = new EmulatorHelper(currentProgram);
        try {
            emu.setMemoryFaultHandler(new MemoryFaultHandler() {
                public boolean unknownAddress(Address address, boolean write) { return false; }
                public boolean uninitializedRead(Address address, int size, byte[] buf, int offset) {
                    return false;
                }
            });
            for (int i = 0; i < 16; i++) {
                emu.writeRegister("a" + i, 0);
                emu.writeRegister("d" + i, 0);
            }
            emu.writeRegister("PSW", 0);
            emu.writeRegister("a0", RAM);
            emu.writeRegister("a15", RAM + l.modeStatus);
            emu.writeRegister("d2", result);
            put(emu, RAM + l.modeStatus, 0);
            put(emu, RAM + l.modeStatus - 4, 0);
            put(emu, l.flag, bit);
            put(emu, RAM + l.qualifierStatus, qualifier);
            put(emu, RAM + l.qualifierEnable, 0);
            put(emu, l.qualifierGate, 0);
            execute(emu, l.classify, l.classified);

            emu.writeRegister("a12", RAM + l.hold);
            put(emu, RAM + l.hold, retained < 0 ? 0 : 16);
            put(emu, RAM + l.selector, retained < 0 ? 255 : retained);
            put(emu, l.shiftGate, 1);
            execute(emu, l.select, l.selected);
            int expected = retained >= 0 ? retained :
                result == 1 ? 2 : (result == 2 || bit == 1) && qualifier == 0 ? 1 : 0;
            if (emu.readMemoryByte(toAddr(RAM + l.selector)) != (byte) expected) {
                throw new IllegalStateException("Wrong selector: expected " + expected);
            }

            emu.writeRegister("a2", INPUT);
            put(emu, INPUT, 0xff);
            put(emu, RAM + l.encoded, 1);
            long call = l.zeroCall + (expected == 0 ? 0 : expected == 1 ? 0x24 : 0x44);
            execute(emu, l.dispatch, call);
            long table = l.firstTable + (expected == 0 ? 0xd2 : expected == 1 ? 0x1a4 : 0);
            if (emu.readRegister("a4").longValue() != table ||
                emu.readRegister("d4").intValue() != -1 || emu.readRegister("d5").intValue() != 1) {
                throw new IllegalStateException("Wrong lookup arguments for selector " + expected);
            }
            int timer = expected == 0 ? 2 : expected == 1 ? 4 : 0;
            if (expected >= 2) {
                emu.writeRegister("d2", 0);
                execute(emu, call + 4, call + 12);
            }
            if (emu.readRegister("a15").longValue() != l.firstTimer + timer) {
                throw new IllegalStateException("Wrong timer pointer for selector " + expected);
            }
        } finally {
            emu.dispose();
        }
    }

    private boolean matches(long address, String hex) throws Exception {
        byte[] expected = HexFormat.of().parseHex(hex);
        return currentProgram.getMemory().contains(toAddr(address), toAddr(address + expected.length - 1)) &&
            java.util.Arrays.equals(getBytes(toAddr(address), expected.length), expected);
    }

    private void put(EmulatorHelper emu, long address, int value) {
        emu.writeMemoryValue(toAddr(address), 1, value);
    }

    private void execute(EmulatorHelper emu, long start, long stop) throws Exception {
        emu.writeRegister(emu.getPCRegister(), start);
        for (int i = 0; i < 96; i++) {
            if (emu.getExecutionAddress().equals(toAddr(stop))) {
                return;
            }
            if (!emu.step(monitor)) {
                throw new IllegalStateException(emu.getExecutionAddress() + ": " + emu.getLastError());
            }
        }
        throw new IllegalStateException("Did not reach " + Long.toHexString(stop));
    }
}
