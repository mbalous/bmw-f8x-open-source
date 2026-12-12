// Execute a bounded interpolation helper against synthetic bracket inputs.
//@category S55

import java.security.MessageDigest;
import java.util.HexFormat;

import ghidra.app.emulator.EmulatorHelper;
import ghidra.app.script.GhidraScript;
import ghidra.pcode.memstate.MemoryFaultHandler;
import ghidra.program.model.address.Address;

public class S55PriorityInterpolationProbe extends GhidraScript {
    private static final String CSL_SHA =
        "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89";
    private static final long COOLING_CODE3_CURVE = 0x8018afaeL;
    private static final String MANUAL_COOLING_CODE3 = "040000003c007800c800102710271c251c25";
    private static final long COOLING_TARGET = 0xd000babcL;
    private static final long COOLING_FILTER_STATE = 0xd000c52cL;

    private void checkImage() throws Exception {
        if (!currentProgram.getLanguageID().toString().equals("tricore:LE:32:default")) {
            throw new IllegalStateException("Expected TriCore LE language");
        }
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] chunk = new byte[65536];
        for (long offset = 0; offset < 0x400000; offset += chunk.length) {
            if (currentProgram.getMemory().getBytes(toAddr(0x80000000L + offset), chunk)
                    != chunk.length) {
                throw new IllegalStateException("Incomplete reference image");
            }
            digest.update(chunk);
        }
        if (!HexFormat.of().formatHex(digest.digest()).equals(CSL_SHA)) {
            throw new IllegalStateException("Current memory is not the expected CSL reference");
        }
    }

    private EmulatorHelper emulator(StringBuilder fault) {
        EmulatorHelper emu = new EmulatorHelper(currentProgram);
        emu.setMemoryFaultHandler(new MemoryFaultHandler() {
            public boolean unknownAddress(Address address, boolean write) {
                fault.append(" unknown ").append(address).append(" write=").append(write);
                return false;
            }
            public boolean uninitializedRead(Address address, int size, byte[] buf, int offset) {
                fault.append(" uninitialized ").append(address).append(" size=").append(size);
                return false;
            }
        });
        for (int i = 0; i < 16; i++) {
            emu.writeRegister("d" + i, 0);
            emu.writeRegister("a" + i, 0);
        }
        emu.writeRegister("PSW", 0);
        return emu;
    }

    private int execute(EmulatorHelper emu, StringBuilder fault, long start, long stop)
            throws Exception {
        return execute(emu, fault, start, stop, 128);
    }

    private int execute(EmulatorHelper emu, StringBuilder fault, long start, long stop,
            int limit) throws Exception {
        return execute(emu, fault, start, limit, stop, stop, stop);
    }

    private int execute(EmulatorHelper emu, StringBuilder fault, long start,
            int limit, long stop, long second, long third) throws Exception {
        emu.writeRegister(emu.getPCRegister(), start);
        int steps = 0;
        long pc = start;
        while (pc != stop && pc != second && pc != third && steps++ < limit) {
            if (!emu.step(monitor) || fault.length() != 0) {
                throw new IllegalStateException(emu.getExecutionAddress() + ": " +
                    fault + " " + emu.getLastError());
            }
            pc = emu.getExecutionAddress().getOffset();
        }
        if ((pc != stop && pc != second && pc != third) || fault.length() != 0) {
            throw new IllegalStateException("Expected stop " + Long.toHexString(stop) +
                ", got " + emu.getExecutionAddress() + " " + fault);
        }
        return steps;
    }

    private void probe(String name, long table, int xFraction, byte[] replacement,
            int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", table + 24);
            emu.writeRegister("a5", 0x70000000L);
            emu.writeRegister("a6", 0x70000010L);
            emu.writeMemory(toAddr(0x70000000L),
                new byte[] {6, 2, (byte) xFraction, (byte) (xFraction >> 8)});
            emu.writeMemory(toAddr(0x70000010L), new byte[] {10, 5, 0, 0});
            if (replacement != null) {
                emu.writeMemory(toAddr(table + 74), replacement);
            }
            int steps = execute(emu, fault, 0x80287b30L, 0x80287baeL);
            int actual = emu.readRegister("d2").intValue();
            if (actual != expected) {
                throw new IllegalStateException(name + ": expected " + expected + ", got " + actual);
            }
            println(name + ": " + actual + " (" + steps + " instructions)");
        }
        finally {
            emu.dispose();
        }
    }

    private void threshold(int previous, int low, int high, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a12", base - 6274);
            emu.writeRegister("a15", base - 6270);
            emu.writeRegister("d2", high);
            emu.writeMemoryValue(toAddr(base - 6270), 2, low);
            emu.writeMemoryValue(toAddr(base - 6276), 2, previous);
            execute(emu, fault, 0x802cd5b6L, 0x802cd5e2L);
            int actual = emu.readMemoryByte(toAddr(base - 465)) & 0xff;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("threshold: expected " + expected + ", got " +
                    actual + " " + fault);
            }
            println("threshold " + previous + "/" + low + "/" + high + ": state " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void signedBracket(long table, int input, int index, int fraction) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", table + 2);
            emu.writeRegister("a10", 0x70001000L);
            emu.writeRegister("d4", 6);
            emu.writeRegister("d5", input);
            emu.writeMemory(toAddr(0x70000ff8L), new byte[8]);
            execute(emu, fault, 0x80288de6L, 0x80288e90L);
            int actual = emu.readRegister("d2").intValue();
            int expected = (fraction << 16) | (index << 8) | 6;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("signed bracket " + input + ": expected " +
                    Integer.toHexString(expected) + ", got " + Integer.toHexString(actual) +
                    " " + fault);
            }
            println("signed bracket " + Long.toHexString(table) + " input=" + input +
                ": index=" + index + " fraction=" + fraction);
        }
        finally {
            emu.dispose();
        }
    }

    private void stepWitness(boolean manual) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", 0x801a6658L + 24);
            emu.writeRegister("a5", 0x70000000L);
            emu.writeRegister("a6", 0x70000010L);
            emu.writeMemory(toAddr(0x70000000L), new byte[] {6, 0, (byte) 3440, 13});
            emu.writeMemory(toAddr(0x70000010L), new byte[] {10, 6, 0, 0});
            if (manual) {
                emu.writeMemory(toAddr(0x801a6690L), new byte[] {(byte) 150, 0});
            }
            execute(emu, fault, 0x80287b30L, 0x80287baeL);
            int actual = emu.readRegister("d2").intValue();
            int expected = manual ? 131 : 130;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("step witness: expected " + expected +
                    ", got " + actual + " " + fault);
            }
            println("state1 witness x=821 y=6 manual=" + manual + ": " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void lookupWitness(boolean manual) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", 0x801a5bd2L + 24);
            emu.writeRegister("a5", 0x70000000L);
            emu.writeRegister("a6", 0x70000010L);
            emu.writeMemory(toAddr(0x70000000L), new byte[] {6, 0, (byte) 655, 2});
            emu.writeMemory(toAddr(0x70000010L), new byte[] {10, 4, 0, 0});
            if (manual) {
                emu.writeMemory(toAddr(0x801a5c06L), new byte[] {(byte) 0xa8, 0});
            }
            execute(emu, fault, 0x80287b30L, 0x80287baeL);
            int actual = emu.readRegister("d2").intValue();
            int expected = manual ? 83 : 82;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("lookup witness: expected " + expected +
                    ", got " + actual + " " + fault);
            }
            println("lookup witness x=606 y=4 manual=" + manual + ": " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void byteBracket(int input) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", 0x801a5be0L);
            emu.writeRegister("a10", 0x70001000L);
            emu.writeRegister("d4", 10);
            emu.writeRegister("d5", input);
            emu.writeMemory(toAddr(0x70000ff8L), new byte[8]);
            execute(emu, fault, 0x80288d0aL, 0x80288db0L);
            int actual = emu.readRegister("d2").intValue();
            int expected = (Math.min(input, 9) << 8) | 10;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("byte bracket " + input + ": expected " +
                    Integer.toHexString(expected) + ", got " + Integer.toHexString(actual) +
                    " " + fault);
            }
        }
        finally {
            emu.dispose();
        }
    }

    private void companionGain(long table, int row, int fraction) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a4", table + 34);
            emu.writeRegister("a5", 0x70000000L);
            emu.writeRegister("a6", 0x70000010L);
            emu.writeMemory(toAddr(0x70000000L),
                new byte[] {8, (byte) row, (byte) fraction, (byte) (fraction >> 8)});
            emu.writeMemory(toAddr(0x70000010L), new byte[] {16, 11, 0, 0});
            execute(emu, fault, 0x80287bb0L, 0x80287c3cL);
            int actual = emu.readRegister("d2").intValue();
            if (fault.length() != 0 || actual != 64) {
                throw new IllegalStateException("companion gain at " + Long.toHexString(table) +
                    ": expected 64, got " + actual + " " + fault);
            }
            println("companion gain " + Long.toHexString(table) + " row=" + row +
                " fraction=" + fraction + ": " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void integrate(int accumulator, int step, int additive, int lower, int upper,
            int expectedAccumulator, int expectedBounded) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a2", base - 6350);
            emu.writeRegister("a3", base - 6272);
            emu.writeRegister("d0", accumulator);
            emu.writeRegister("d1", additive);
            emu.writeMemoryValue(toAddr(base - 6350), 2, step);
            emu.writeMemoryValue(toAddr(base - 7114), 2, lower);
            emu.writeMemoryValue(toAddr(base - 6254), 2, upper);
            execute(emu, fault, 0x802cdb6aL, 0x802cdba0L);
            byte[] updated = emu.readMemory(toAddr(base - 6272), 2);
            byte[] bounded = emu.readMemory(toAddr(base - 6276), 2);
            int actualAccumulator = (short) ((updated[0] & 0xff) | (updated[1] & 0xff) << 8);
            int actualBounded = (short) ((bounded[0] & 0xff) | (bounded[1] & 0xff) << 8);
            if (fault.length() != 0 || actualAccumulator != expectedAccumulator ||
                    actualBounded != expectedBounded) {
                throw new IllegalStateException("integration: expected " + expectedAccumulator +
                    "/" + expectedBounded + ", got " + actualAccumulator + "/" +
                    actualBounded + " " + fault);
            }
            println("integration step=" + step + " upper=" + upper + ": " +
                actualAccumulator + "/" + actualBounded);
        }
        finally {
            emu.dispose();
        }
    }

    private void scale(int state, int cell, int gain, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        long stack = 0x70020000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a10", stack);
            emu.writeRegister("a2", base - 6632);
            emu.writeRegister("d2", gain);
            emu.writeMemoryValue(toAddr(stack + 12), 4, 0);
            emu.writeMemoryValue(toAddr(base - (state == 1 ? 6364 : 6362)), 2, cell);
            long start = state == 1 ? 0x802cd674L : 0x802cd744L;
            long stop = state == 1 ? 0x802cd68eL : 0x802cd75eL;
            execute(emu, fault, start, stop);
            byte[] bytes = emu.readMemory(toAddr(base - 6632 + (state - 1) * 2), 2);
            int actual = (short) ((bytes[0] & 0xff) | (bytes[1] & 0xff) << 8);
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("scale: expected " + expected + ", got " +
                    actual + " " + fault);
            }
            println("state" + state + " first scaling " + cell + "*" + gain + "/64: " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void latch(int previous, int e, int f, int s, int control, int reference,
            int threshold, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        long pointer = 0x70030000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a4", base - 499);
            emu.writeMemoryValue(toAddr(base - 6764), 4, pointer);
            emu.writeMemoryValue(toAddr(pointer), 1, previous);
            emu.writeMemoryValue(toAddr(base - 499), 1, e);
            emu.writeMemoryValue(toAddr(base - 495), 1, f);
            emu.writeMemoryValue(toAddr(base - 496), 1, s);
            emu.writeMemoryValue(toAddr(base - 6254), 2, control);
            emu.writeMemoryValue(toAddr(base - 6266), 2, reference);
            emu.writeMemoryValue(toAddr(base - 6306), 2, threshold);
            execute(emu, fault, 0x802ccebeL, 0x802ccf28L);
            int actual = emu.readMemoryByte(toAddr(pointer)) & 0xff;
            int enabled = (emu.readMemoryByte(toAddr(base - 499)) >>> 6) & 1;
            long slot = Integer.toUnsignedLong(java.nio.ByteBuffer.wrap(
                emu.readMemory(toAddr(base - 6764), 4))
                .order(java.nio.ByteOrder.LITTLE_ENDIAN).getInt());
            if (slot != pointer || actual != expected || enabled != (expected != 0 ? 1 : 0)) {
                throw new IllegalStateException("latch: expected " + expected + ", got " +
                    actual + " enable=" + enabled + " slot=" + Long.toHexString(slot));
            }

            println("latch " + previous + "/" + e + "/" + f + "/" + s +
                ": " + actual + " enable=" + enabled);
        }
        finally {
            emu.dispose();
        }
    }

    private void selectorProvenance() throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            long slot = 0xd0007394L;
            long encoded = 0xd000815fL;
            long coding = 0xd0018dfcL;
            byte[] codingSentinel = {0x21, 0x43, 0x65, (byte) 0x87};
            emu.writeMemoryValue(toAddr(slot), 4, 0xd0000170L);
            emu.writeMemoryValue(toAddr(encoded), 1, 0xff);
            emu.writeMemory(toAddr(coding), codingSentinel);
            execute(emu, fault, 0x801161daL, 0x801161f6L, 60000);
            if (!java.util.Arrays.equals(emu.readMemory(toAddr(slot), 4), new byte[4]) ||
                    (emu.readMemoryByte(toAddr(encoded)) & 0xff) != 0 ||
                    !java.util.Arrays.equals(emu.readMemory(toAddr(coding), 4), codingSentinel)) {
                throw new IllegalStateException("First startup descriptor clear coverage changed");
            }

            emu.writeMemoryValue(toAddr(0xd0003baaL), 1, 0x81);
            execute(emu, fault, 0x80138ec8L, 0x80138edcL);
            if ((emu.readMemoryByte(toAddr(encoded)) & 0xff) != 0x81) {
                throw new IllegalStateException("Encoded-source active copy changed");
            }
            emu.writeMemoryValue(toAddr(0xd0003baaL), 1, 0xa0);
            execute(emu, fault, 0x80351016L, 0x8035102aL);
            if ((emu.readMemoryByte(toAddr(encoded)) & 0xff) != 0xa0) {
                throw new IllegalStateException("Encoded-source alternate copy changed");
            }

            emu.writeRegister("a2", 0x800363a4L);
            emu.writeRegister("d0", 0x394);
            emu.writeRegister("d10", 0x80030000L);
            execute(emu, fault, 0x800ef4daL, 0x800ef542L);
            if (emu.readRegister("a4").longValue() != 0xd0018dc4L ||
                    emu.readRegister("a5").longValue() != 0x80034830L ||
                    emu.readRegister("d4").intValue() != 0x70) {
                throw new IllegalStateException("Block 8 default-copy arguments changed");
            }
            execute(emu, fault, 0x800c1302L, 0x800c1342L, 512);
            if (!java.util.Arrays.equals(emu.readMemory(toAddr(coding), 4),
                    new byte[] {1, (byte) 0xfe, 0, 0})) {
                throw new IllegalStateException("Block 8 stock default did not populate D0018DFC");
            }
            println("Selector provenance: first clear, both byte copies and block 8 default verified");
        }
        finally {
            emu.dispose();
        }
    }

    private void secondScale(int state, int intermediate, int factor, int expected)
            throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a2", base - 6632);
            emu.writeMemoryValue(toAddr(base - 6632 + (state - 1) * 2), 2, intermediate);
            emu.writeMemoryValue(toAddr(base - (state == 1 ? 470 : 469)), 1, factor);
            long start = state == 1 ? 0x802cd6d8L : 0x802cd7a8L;
            long stop = state == 1 ? 0x802cd6f4L : 0x802cd7c4L;
            execute(emu, fault, start, stop);
            int actual = emu.readRegister("d15").intValue();
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("second scale: expected " + expected +
                    ", got " + actual + " " + fault);
            }
            println("state" + state + " second scaling " + intermediate + "*" + factor +
                "/16: " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void selectorWrite(int lookupResult, int oldByte, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long pointer = 0x70030000L;
        try {
            emu.writeRegister("a15", pointer);
            emu.writeRegister("d2", lookupResult);
            emu.writeMemoryValue(toAddr(pointer), 1, oldByte);
            execute(emu, fault, 0x802cbbc8L, 0x802cbbd8L);
            int actual = emu.readMemoryByte(toAddr(pointer)) & 0xff;
            if (fault.length() != 0 || actual != expected) {
                throw new IllegalStateException("selector write: expected " + expected +
                    ", got " + actual + " " + fault);
            }
            println("selector write " + lookupResult + "/" + oldByte + ": " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void consumer(int published, int other, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a15", base - 6370);
            emu.writeRegister("d2", 0);
            emu.writeMemoryValue(toAddr(base - 6370), 2, published);
            emu.writeMemoryValue(toAddr(base - 7466), 2, other);
            execute(emu, fault, 0x802cff8cL, 0x802cffaeL);
            byte[] copy = emu.readMemory(toAddr(base - 6182), 2);
            byte[] sum = emu.readMemory(toAddr(base - 5976), 2);
            int actualCopy = (short) ((copy[0] & 0xff) | (copy[1] & 0xff) << 8);
            int actualSum = (short) ((sum[0] & 0xff) | (sum[1] & 0xff) << 8);
            if (fault.length() != 0 || actualCopy != published || actualSum != expected) {
                throw new IllegalStateException("consumer copy/sum " + actualCopy + "/" +
                    actualSum + " " + fault);
            }
            println("consumer " + published + "+" + other + ": " + actualSum);
        }
        finally {
            emu.dispose();
        }
    }

    private void missingContextFails() throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("a0", 0x70010000L);
            try {
                execute(emu, fault, 0x802ccebeL, 0x802ccf28L);
            }
            catch (IllegalStateException expected) {
                if (!fault.toString().contains("uninitialized")) {
                    throw expected;
                }
                println("missing context rejected: " + fault);
                return;
            }
            throw new IllegalStateException("Missing-context probe unexpectedly succeeded");
        }
        finally {
            emu.dispose();
        }
    }

    private void state3WideMultiplyStatus() throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        try {
            emu.writeRegister("d2", 10000);
            emu.writeRegister("d0", 0x51eb851fL);
            execute(emu, fault, 0x802cd86cL, 0x802cd870L);
            long actual = emu.readRegister("e0").longValue();
            long mathematical = 10000L * 0x51eb851fL;
            println("state3 MUL 73026a00 at 802CD86C: pcode e0=" + actual +
                ", signed 64-bit mathematical product=" + mathematical);
            if (actual != mathematical) {
                printerr("LIMITATION: wide MUL p-code disagrees with a full-width product; " +
                    "state3 arithmetic is NOT validated. Do not repair ECU code or trust " +
                    "r2ghidra agreement as independent proof.");
            }
            else {
                println("Wide multiply matched this input; complete state3 remains unvalidated.");
            }
        }
        finally {
            emu.dispose();
        }
    }

    private void dynamicFactor(boolean enabled, int mask, int mode, int numerator,
            int mode3Byte, int otherByte, int expected) throws Exception {
        StringBuilder fault = new StringBuilder();
        EmulatorHelper emu = emulator(fault);
        long base = 0x70010000L;
        try {
            emu.writeRegister("a0", base);
            emu.writeRegister("a10", base + 0x200);
            emu.writeRegister("a15", enabled ? base : 0);
            emu.writeMemoryValue(toAddr(base + 0x214), 4, numerator);
            emu.writeMemoryValue(toAddr(base + 0x485), 1, mode);
            emu.writeMemoryValue(toAddr(0x801a74d2L), 1, mask);
            emu.writeMemoryValue(toAddr(0x801a74c1L), 1, mode3Byte);
            emu.writeMemoryValue(toAddr(0x801a74c7L), 1, otherByte);
            execute(emu, fault, 0x802cd68eL, 0x802cd6d8L);
            int actual = emu.readMemoryByte(toAddr(base - 470)) & 255;
            if (actual != expected) {
                throw new IllegalStateException("dynamic factor: expected " + expected +
                    ", got " + actual);
            }
            println("dynamic factor enabled=" + enabled + " mask=" + mask +
                " mode=" + mode + ": " + actual);
        }
        finally {
            emu.dispose();
        }
    }

    private void coolingCurve(long table, boolean manual, int input, int expected, long stop)
            throws Exception {
        var fault = new StringBuilder();
        var emu = emulator(fault);
        try {
            if (manual) {
                emu.writeMemory(toAddr(table), HexFormat.of().parseHex(MANUAL_COOLING_CODE3));
            }
            emu.writeRegister("a4", table);
            emu.writeRegister("d4", input);
            execute(emu, fault, 0x802884b4L, stop);
            int actual = (short) emu.readRegister("d2").intValue();
            if (actual != expected) {
                throw new IllegalStateException("Cooling curve input " + input + ": " + actual);
            }
        }
        finally {
            emu.dispose();
        }
    }

    private void coolingFilter(int error, int expected) throws Exception {
        var fault = new StringBuilder();
        var emu = emulator(fault);
        long state = 0x70001000L;
        try {
            emu.writeRegister("a4", state);
            emu.writeRegister("d4", error);
            emu.writeRegister("d5", 1000);
            emu.writeMemoryValue(toAddr(state), 4, 0);
            execute(emu, fault, 0x80289e60L, 0x80289e86L);
            int actual = emu.readRegister("d2").intValue();
            byte[] bytes = emu.readMemory(toAddr(state), 4);
            int updated = java.nio.ByteBuffer.wrap(bytes)
                .order(java.nio.ByteOrder.LITTLE_ENDIAN).getInt();
            if (actual != expected || updated != error * 1000) {
                throw new IllegalStateException("Cooling filter input " + error +
                    ": output " + actual + ", state " + updated);
            }
        }
        finally {
            emu.dispose();
        }
    }

    private int coolingLookup(EmulatorHelper caller, long entry, long stop) throws Exception {
        var fault = new StringBuilder();
        var emu = emulator(fault);
        try {
            emu.writeRegister("a4", caller.readRegister("a4"));
            emu.writeRegister("d4", caller.readRegister("d4"));
            if (caller.readRegister("a4").longValue() == COOLING_CODE3_CURVE) {
                var curveAddress = toAddr(COOLING_CODE3_CURVE);
                emu.writeMemory(curveAddress, caller.readMemory(curveAddress, 18));
            }
            if (entry == 0x80288608L || entry == 0x8028899aL || entry == 0x80288520L) {
                execute(emu, fault, entry, 128, stop, entry + 0x18, entry + 0x28);
            }
            else {
                execute(emu, fault, entry, stop);
            }
            return emu.readRegister("d2").intValue();
        }
        finally {
            emu.dispose();
        }
    }

    private int coolingRam(EmulatorHelper emu, long address, int bytes) {
        byte[] data = emu.readMemory(toAddr(address), bytes);
        return bytes == 1 ? data[0] & 255 : (data[0] & 255) | ((data[1] & 255) << 8);
    }

    private int coolingPublish(EmulatorHelper emu, StringBuilder fault)
            throws Exception {
        execute(emu, fault, 0x80264ea4L, 0x8026501cL);
        emu.writeRegister("d2", coolingLookup(emu, 0x802884b4L, 0x802884e0L));
        execute(emu, fault, 0x80265020L, 0x80265044L);
        emu.writeRegister("d2", coolingLookup(emu, 0x802884b4L, 0x802884e0L));
        boolean mixed = coolingRam(emu, 0xd000c682L, 1) != coolingRam(emu, 0xd000c683L, 1);
        long entry = 0x80265048L;
        if (mixed) {
            execute(emu, fault, entry, 0x8026518eL);
            // Ghidra's TriCore p-code truncates this signed wide multiply.
            long product = (long) emu.readRegister("d2").intValue() *
                emu.readRegister("d0").intValue();
            emu.writeRegister("d0", (int) product);
            emu.writeRegister("d1", (int) (product >> 32));
            entry = 0x80265192L;
        }
        execute(emu, fault, entry, 0x802651d8L);
        return (short) coolingRam(emu, COOLING_TARGET, 2);
    }

    private void coolingDelayedRead(EmulatorHelper emu, StringBuilder fault, boolean manual,
            String phase, int target, int error, int filtered) throws Exception {
        // Supply the wrapper's register context; use the actual controller RAM slots.
        emu.writeRegister("a15", 0xd000bb5aL);
        execute(emu, fault, 0x8026161eL, 0x80261620L);
        emu.writeRegister("a12", 0xd000ba7cL);
        emu.writeRegister("a14", 0xd000ba7eL);
        emu.writeRegister("a13", 0xd000ba80L);
        emu.writeRegister("a15", COOLING_TARGET);
        emu.writeRegister("d2", 0);
        execute(emu, fault, 0x80261638L, 0x8026166cL);
        execute(emu, fault, 0x80289e60L, 0x80289e86L);
        execute(emu, fault, 0x80261670L, 0x80261674L);
        int actualTarget = (short) coolingRam(emu, COOLING_TARGET, 2);
        int actualError = (short) coolingRam(emu, 0xd000ba7eL, 2);
        int actualFiltered = (short) coolingRam(emu, 0xd000ba80L, 2);
        if (actualTarget != target || actualError != error || actualFiltered != filtered) {
            throw new IllegalStateException(phase + ": target " + actualTarget +
                ", error " + actualError + ", filtered " + actualFiltered);
        }
        println("Cooling " + (manual ? "260a" : "4911 curve") + " " + phase +
            ": target=" + actualTarget + " error=" + actualError + " filtered=" + actualFiltered);
    }

    private void coolingRequest(EmulatorHelper emu, StringBuilder fault, int source,
            boolean enabled, int expectedInput, int expectedRequest) throws Exception {
        emu.writeMemoryValue(toAddr(0xc0003cf0L), 1, source);
        emu.writeMemoryValue(toAddr(0xc0000c70L), 1, enabled ? 32 : 0);
        execute(emu, fault, 0x803542f8L, 0x80354316L);
        int input = (short) coolingRam(emu, 0xd000aca2L, 2);
        emu.writeRegister("a4", 0xd000c68dL);
        emu.writeRegister("a14", 0x7000090bL);
        emu.writeRegister("d11", 0xd000c68bL);
        emu.writeRegister("d10", 0xd001bf83L);
        emu.writeRegister("d14", 0xd000aca2L);
        emu.writeMemoryValue(toAddr(0x70001020L), 4, 0xd000baf0L);
        emu.writeRegister("a2", 0x70001020L);
        emu.writeRegister("d13", 0);
        execute(emu, fault, 0x80266004L, 0x8026626eL, 192);
        int request = coolingRam(emu, 0xd000c691L, 1);
        if (input != expectedInput || request != expectedRequest) {
            throw new IllegalStateException("Cooling source " + source +
                ": input " + input + ", request " + request);
        }
    }

    private void coolingRamp(EmulatorHelper emu, StringBuilder fault, int tick, int pending)
            throws Exception {
        if (tick == 6) {
            execute(emu, fault, 0x802665eaL, 0x8026653cL);
        }
        else {
            execute(emu, fault, 0x802665eaL, 0x80266516L);
            emu.writeRegister("d2", coolingLookup(emu, 0x8028899aL, 0x80288a0cL));
            execute(emu, fault, 0x8026651aL, 0x80266528L);
            emu.writeRegister("d2", coolingLookup(emu, 0x8028899aL, 0x80288a0cL));
            execute(emu, fault, 0x8026652cL, 0x8026652eL);
        }
        int initial = pending == 4 ? 1 : 4;
        if (coolingRam(emu, 0xd000c690L, 1) != (tick == 6 ? pending : initial) ||
                coolingRam(emu, 0xd000c692L, 1) != pending ||
                coolingRam(emu, 0xd000bb8aL, 2) != (tick == 6 ? 0 : tick * 12000) ||
                coolingRam(emu, 0xd000c698L, 1) != (tick > 2 && tick < 6 ? 255 : 0)) {
            throw new IllegalStateException("Unexpected cooling transition to " + pending + " at tick " + tick);
        }
    }

    private void coolingProtection(EmulatorHelper emu, StringBuilder fault, String phase,
            int expectedAggregate, int expectedPublished)
            throws Exception {
        emu.writeRegister("a0", 0xd0008e00L);
        emu.writeRegister("d9", 0xd000644aL);
        emu.writeMemoryValue(toAddr(0xd000644aL), 2, 120);
        emu.writeRegister("d15", (short) coolingRam(emu, 0xd000ba7cL, 2));
        execute(emu, fault, 0x80261674L, 0x8026169aL);
        emu.writeRegister("d2", coolingLookup(emu, 0x80288608L, 0x80288672L));
        execute(emu, fault, 0x8026169eL, 0x802616bcL);
        emu.writeRegister("d2", coolingLookup(emu, 0x80288608L, 0x80288672L));
        execute(emu, fault, 0x802616c0L, 0x802616d8L);
        emu.writeRegister("d2", coolingLookup(emu, 0x8028899aL, 0x80288a0cL));
        execute(emu, fault, 0x802616dcL, 0x802616f0L);
        execute(emu, fault, 0x80289e38L, 0x80289e5eL);
        execute(emu, fault, 0x802616f4L, 0x802616faL);

        coolingArbitration(emu, fault, phase, 0, 1, expectedAggregate,
            expectedAggregate - 1, expectedPublished);
    }

    private void coolingArbitration(EmulatorHelper emu, StringBuilder fault, String phase,
            int competing, int expectedSelector, int expectedAggregate, int expectedScaled,
            int expectedPublished)
            throws Exception {
        // Other terms are fixture inputs, not results from an emulated scheduler.
        emu.writeMemoryValue(toAddr(0xd000c59fL), 1, competing);
        emu.writeRegister("a13", 0xd000c5adL);
        emu.writeRegister("a14", 0xd000644aL);
        emu.writeRegister("d11", 0xd000c59dL);
        emu.writeRegister("d12", 0xd000c59fL);
        emu.writeRegister("d14", 0xd000c690L);
        emu.writeRegister("a12", 0xd000c540L);
        execute(emu, fault, 0x80261894L, 0x80261a84L, 192);
        emu.writeRegister("d4", competing);
        execute(emu, fault, 0x80261b5aL, 128, 0x80261cc0L, 0x80261cceL, 0x80261cceL);
        if (emu.getExecutionAddress().getOffset() == 0x80261cc0L) {
            emu.writeRegister("d2", coolingLookup(emu, 0x8028899aL, 0x80288a0cL));
            execute(emu, fault, 0x80261cc4L, 0x80261cceL);
        }
        execute(emu, fault, 0x80261cceL, 0x80261ce4L);
        emu.writeRegister("d2", coolingLookup(emu, 0x80288520L, 0x80288586L));
        execute(emu, fault, 0x80261ce8L, 0x80261cf8L);
        int current = coolingRam(emu, 0xd000c564L, 1);
        int pending = coolingRam(emu, 0xd000c565L, 1);
        int aggregate = coolingRam(emu, 0xd000c5a7L, 1);
        int selected = coolingRam(emu, 0xd000c5a4L, 1);
        int scaled = coolingRam(emu, 0xd000c5a5L, 1);
        int published = coolingRam(emu, 0xd000c59bL, 1);
        if (current != expectedSelector || pending != current || aggregate != expectedAggregate ||
                selected != (current == 1 ? aggregate : 255) || scaled != expectedScaled ||
                published != expectedPublished) {
            throw new IllegalStateException(phase + ": selectors=" + current + "/" + pending +
                " aggregate=" + aggregate + " selected=" + selected + " scaled=" + scaled + " output=" + published +
                " terms=" + coolingRam(emu, 0xd000c5acL, 1) + "/" +
                coolingRam(emu, 0xd000c5a1L, 1));
        }
        println("Cooling protection " + phase + ": selectors=" + current + "/" + pending +
            " aggregate=" + aggregate + " selected=" + selected + " scaled=" + scaled + " output=" + published);
    }

    private void coolingSelectorPath(boolean manual, int expectedMixed, int expectedCommitted,
            boolean normalExit)
            throws Exception {
        var fault = new StringBuilder();
        var emu = emulator(fault);
        try {
            if (manual) {
                emu.writeMemory(toAddr(COOLING_CODE3_CURVE),
                    HexFormat.of().parseHex(MANUAL_COOLING_CODE3));
            }
            emu.writeMemory(toAddr(0xd000bb60L), new byte[0x30]);
            emu.writeMemory(toAddr(0xd000c670L), new byte[0x2a]);
            emu.writeMemoryValue(toAddr(0xd000c690L), 1, 1);
            emu.writeMemoryValue(toAddr(0xd000c692L), 1, 1);
            emu.writeMemoryValue(toAddr(0x7000090bL), 1, 0);
            emu.writeRegister("a10", 0x70001000L);
            emu.writeMemory(toAddr(0x70001000L), new byte[8]);
            emu.writeMemoryValue(toAddr(0xd000bb5aL), 2, 10000);
            emu.writeMemory(toAddr(0xd000babcL), new byte[6]);
            emu.writeMemory(toAddr(0xd000ba7cL), new byte[6]);
            emu.writeMemory(toAddr(0xd000c524L), new byte[0x50]);
            emu.writeMemory(toAddr(0xd000c590L), new byte[0x20]);
            emu.writeMemoryValue(toAddr(0xd000baf0L), 1, 0);
            emu.writeMemoryValue(toAddr(0xd001bf83L), 1, 0);
            emu.writeMemoryValue(toAddr(0xd00096f9L), 1, 0);
            emu.writeMemoryValue(toAddr(COOLING_FILTER_STATE), 4, 0);
            coolingRequest(emu, fault, 106, true, 315, 0);
            coolingRequest(emu, fault, 107, true, 322, 4);
            for (int tick = 1; tick <= 6; tick++) {
                coolingRamp(emu, fault, tick, 4);
                if (tick == 3) {
                    emu.writeMemoryValue(toAddr(0xd000c698L), 1, 128);
                    int target = coolingPublish(emu, fault);
                    if (target != expectedMixed) {
                        throw new IllegalStateException("Mixed cooling target: " + target);
                    }
                }
            }
            // Separate the earlier supplied-blend witness from the delayed-read sequence.
            execute(emu, fault, 0x80283dceL, 0x80283de2L);
            coolingDelayedRead(emu, fault, manual, "entry/previous fixed publication",
                11000, -1000, -15);
            if (coolingPublish(emu, fault) != expectedCommitted) {
                throw new IllegalStateException("Unexpected committed code-3 target");
            }
            coolingDelayedRead(emu, fault, manual, "first read after code-3 publication",
                expectedCommitted, manual ? 500 : 1500, manual ? -7 : 7);
            if (coolingPublish(emu, fault) != expectedCommitted) {
                throw new IllegalStateException("Unexpected held code-3 target");
            }
            coolingDelayedRead(emu, fault, manual, "second code-3 read",
                expectedCommitted, manual ? 500 : 1500, manual ? 0 : 30);

            if (normalExit) {
                coolingProtection(emu, fault, "code 3", manual ? 17 : 31, manual ? 40 : 51);
                coolingRequest(emu, fault, 113, true, 367, 4);
                coolingRequest(emu, fault, 114, true, 375, 5);
                int[][] rampReads = manual ?
                    new int[][] {{7, 20, 43}, {15, 24, 46}, {22, 27, 48},
                        {53, 41, 58}, {82, 55, 69}, {112, 65, 77}} :
                    new int[][] {{53, 41, 58}, {75, 52, 67}, {96, 62, 75},
                        {125, 67, 79}, {154, 70, 82}, {182, 74, 85}};
                for (int tick = 1; tick <= 6; tick++) {
                    coolingRamp(emu, fault, tick, 5);
                    int[] read = rampReads[tick - 1];
                    String phase = "normal exit tick " + tick;
                    coolingDelayedRead(emu, fault, manual, phase, tick <= 3 ? expectedCommitted : 8000,
                        tick <= 3 ? (manual ? 500 : 1500) : 2000, read[0]);
                    coolingProtection(emu, fault, phase, read[1], read[2]);
                    int target = coolingPublish(emu, fault);
                    if (target != (tick < 3 ? expectedCommitted : 8000)) {
                        throw new IllegalStateException("Unexpected normal-exit target " + target + " at tick " + tick);
                    }
                }
                execute(emu, fault, 0x802665eaL, 0x80266896L);
                coolingDelayedRead(emu, fault, manual, "first read after normal exit",
                    8000, 2000, manual ? 140 : 210);
                coolingProtection(emu, fault, "code 4 with filter carryover",
                    manual ? 69 : 77, manual ? 81 : 88);
                coolingArbitration(emu, fault, "code 4 with competing term", 200, 1, 200, 199, 187);
                emu.writeMemoryValue(toAddr(0xd000c690L), 1, 6);
                emu.writeMemoryValue(toAddr(0xd000c692L), 1, 6);
                coolingArbitration(emu, fault, "alternate mapped selector", 0, 2,
                    manual ? 69 : 77, 255, 233);
                return;
            }

            coolingRequest(emu, fault, 106, true, 315, 0);
            execute(emu, fault, 0x802665eaL, 0x80266896L);
            if (coolingRam(emu, 0xd000c690L, 1) != 4) {
                throw new IllegalStateException("Below-threshold request unexpectedly left raw 4");
            }

            execute(emu, fault, 0x80283dceL, 0x80283de2L);
            execute(emu, fault, 0x8025be20L, 0x8025be60L);
            if ((short) coolingRam(emu, 0xd000bab2L, 2) != -1000) {
                throw new IllegalStateException("Adjacent fixed-target reader did not converge");
            }
            coolingDelayedRead(emu, fault, manual, "fixed overwrite with retained filter",
                11000, -1000, manual ? -14 : 14);

            coolingRequest(emu, fault, 107, false, 322, 11);
            execute(emu, fault, 0x802665eaL, 0x802667fcL);
            if (coolingRam(emu, 0xd000c690L, 1) != 11 ||
                    coolingRam(emu, 0xd000c692L, 1) != 11 ||
                    coolingRam(emu, 0xd000c698L, 1) != 0 ||
                    coolingPublish(emu, fault) != 13000) {
                throw new IllegalStateException("Expected cooling reset to raw 11");
            }
            coolingDelayedRead(emu, fault, manual, "first read after reset publication",
                13000, -3000, manual ? -60 : -31);

        }
        finally {
            emu.dispose();
        }
    }

    private void typeIndexedCalibrationBank() throws Exception {
        var fault = new StringBuilder();
        var emu = emulator(fault);
        try {
            emu.writeRegister("a0", 0xd0008e00L);
            emu.writeRegister("a9", 0x801541dcL);
            emu.writeMemoryValue(toAddr(0xd0002376L), 2, 320);
            for (int[] row : new int[][] {{1, 4, 3}, {0, 4, 1}, {0, 8, 1}, {0, 1, 2}}) {
                emu.writeMemoryValue(toAddr(0xc0003e4cL), 1, row[0]);
                emu.writeMemoryValue(toAddr(0xc0003e3cL), 1, row[1]);
                emu.writeRegister("a2", 0xc0004292L);
                emu.writeMemoryValue(toAddr(0xc0004292L), 1, 1);
                emu.writeRegister("d2", 100);
                execute(emu, fault, 0x800bab54L, 0x800bac40L);
                if (emu.readRegister("d15").intValue() != 100 + 10 * row[2]) {
                    throw new IllegalStateException("Unexpected type-indexed calibration output");
                }
            }
            println("PASS: type-indexed calibration banks and gate precedence");
        }
        finally {
            emu.dispose();
        }
    }

    public void run() throws Exception {
        checkImage();
        signedBracket(0x801a5bd2L, -32768, 0, 0);
        signedBracket(0x801a5bd2L, 600, 0, 0);
        signedBracket(0x801a5bd2L, 606, 0, 655);
        signedBracket(0x801a5bd2L, 1598, 1, 65208);
        signedBracket(0x801a5bd2L, 5600, 5, 0);
        signedBracket(0x801a5bd2L, 32767, 5, 0);
        signedBracket(0x801a6658L, 821, 0, 3440);
        for (int input = 0; input <= 255; input++) {
            byteBracket(input);
        }
        println("byte bracket: all 256 inputs matched");
        lookupWitness(false);
        lookupWitness(true);
        stepWitness(false);
        stepWitness(true);
        for (long table : new long[] {0x801a5738L, 0x801a5696L}) {
            companionGain(table, 0, 0);
            companionGain(table, 3, 32768);
            companionGain(table, 7, 0);
        }
        threshold(82, 82, 414, 2);
        threshold(82, 83, 414, 1);
        probe("lower CSL knot", 0x801a5bd2L, 0, null, -146);
        probe("lower manual cell knot", 0x801a5bd2L, 0, new byte[] {(byte) 0x90, 0}, 144);
        probe("upper CSL knot", 0x801a5cf2L, 0, null, 361);
        probe("upper manual cell knot", 0x801a5cf2L, 0, new byte[] {0x37, 1}, 311);
        probe("state1 CSL knot", 0x801a6658L, 0, null, 280);
        probe("state1 manual cell knot", 0x801a6658L, 0, new byte[] {(byte) 0xbe, 0}, 190);
        probe("state1 low-byte hybrid knot", 0x801a6658L, 0, new byte[] {(byte) 0xbe}, 446);
        probe("state1 CSL midpoint", 0x801a6658L, 32768, null, 319);
        probe("state1 manual cell midpoint", 0x801a6658L, 32768,
            new byte[] {(byte) 0xbe, 0}, 274);
        probe("state1 low-byte hybrid midpoint", 0x801a6658L, 32768,
            new byte[] {(byte) 0xbe}, 402);
        probe("state2 CSL knot", 0x801a6538L, 0, null, 105);
        probe("state2 manual cell knot", 0x801a6538L, 0, new byte[] {(byte) 0xa5, 0}, 165);
        probe("lower signed midpoint", 0x801a5bd2L, 32768, null, -158);
        threshold(99, 100, 200, 1);
        threshold(100, 100, 200, 2);
        threshold(199, 100, 200, 2);
        threshold(200, 100, 200, 3);
        threshold(150, 200, 100, 1);
        for (int state = 1; state <= 2; state++) {
            scale(state, -65, 1, -1);
            scale(state, 32767, 255, 32767);
            scale(state, 190, 64, 190);
            secondScale(state, -17, 1, -1);
            secondScale(state, 32767, 255, 32767);
            secondScale(state, 190, 16, 190);
        }
        scale(1, 130, 64, 130);
        scale(1, 131, 64, 131);
        secondScale(1, 130, 16, 130);
        secondScale(1, 131, 16, 131);
        selectorProvenance();
        latch(255, 0, 32, 8, 0, 0, 0, 0);
        latch(1, 10, 32, 0, 9, 0, 10, 0);
        latch(0, 10, 0, 0, 10, 0, 10, 1);
        latch(0, 2, 32, 0, 10, 0, 10, 1);
        latch(255, 2, 0, 0, 10, 0, 10, 255);
        latch(0, 2, 0, 8, -32768, 32767, 32767, 1);
        selectorWrite(2, 255, 239);
        selectorWrite(3, 0, 16);
        consumer(-200, 100, -100);
        consumer(32000, 2000, 32767);
        consumer(-32000, -2000, -32768);
        integrate(0, 130, 0, -32768, 32767, 130, 130);
        integrate(0, 131, 0, -32768, 32767, 131, 131);
        integrate(0, 130, 0, -32768, 120, 130, 120);
        integrate(0, 131, 0, -32768, 120, 131, 120);
        integrate(32760, 10, 0, -32768, 32767, 32767, 32767);
        dynamicFactor(false, 1, 3, 255, 255, 1, 16);
        dynamicFactor(true, 0, 3, 255, 255, 1, 16);
        dynamicFactor(true, 1, 3, 128, 32, 64, 32);
        dynamicFactor(true, 1, 2, 128, 32, 64, 64);
        dynamicFactor(true, 1, 3, 255, 255, 1, 255);
        dynamicFactor(true, 1, 3, 0, 255, 1, 0);
        state3WideMultiplyStatus();
        coolingCurve(0x8018afaeL, true, 61, 9992, 0x8028851eL);
        coolingCurve(0x8018afaeL, false, 61, 9746, 0x8028851eL);
        coolingCurve(0x8018afaeL, true, 320, 9500, 0x802884e0L);
        coolingCurve(0x8018afaeL, false, 320, 8500, 0x802884e0L);
        coolingCurve(0x8018afc0L, false, 320, 8000, 0x802884e0L);
        coolingFilter(500, 7);
        coolingFilter(1500, 22);
        coolingFilter(2000, 30);
        println("PASS: cooling curve and filter instruction witnesses");
        coolingSelectorPath(true, 10200, 9500, false);
        coolingSelectorPath(false, 9700, 8500, false);
        coolingSelectorPath(true, 10200, 9500, true);
        coolingSelectorPath(false, 9700, 8500, true);
        println("PASS: cooling normal exit and bounded downstream protection arbitration");
        typeIndexedCalibrationBank();
        println("PASS: cooling request, transition, blend and reset (wide multiply supplied)");
        println("PASS: bounded cooling delayed reads and fixed overwrite; request 0 did not exit raw 4");
        missingContextFails();
        println("PASS: bounded helper probes; no scheduler or live behavior emulated");
    }
}
