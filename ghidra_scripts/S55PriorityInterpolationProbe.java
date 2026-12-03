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
        emu.writeRegister(emu.getPCRegister(), start);
        int steps = 0;
        while (emu.getExecutionAddress().getOffset() != stop && steps++ < 128) {
            if (!emu.step(monitor) || fault.length() != 0) {
                throw new IllegalStateException(fault + " " + emu.getLastError());
            }
        }
        if (emu.getExecutionAddress().getOffset() != stop || fault.length() != 0) {
            throw new IllegalStateException("Instruction limit or memory fault " + fault);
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
            if (fault.length() != 0 || actual != expected || enabled != (expected != 0 ? 1 : 0)) {
                throw new IllegalStateException("latch: expected " + expected + ", got " +
                    actual + " enable=" + enabled + " " + fault);
            }
            println("latch " + previous + "/" + e + "/" + f + "/" + s +
                ": " + actual + " enable=" + enabled);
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
        missingContextFails();
        println("PASS: bounded helper probes; no scheduler or live behavior emulated");
    }
}
