import java.util.Arrays;
import java.util.HexFormat;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.BookmarkType;
import ghidra.program.model.symbol.SourceType;

public class S55ShiftSelectorAnnotations extends GhidraScript {
    @Override
    protected void run() throws Exception {
        if (!"tricore:LE:32:default".equals(currentProgram.getLanguageID().toString())) {
            throw new IllegalStateException("Expected TriCore little-endian");
        }

        boolean stock = matches(0x802d013aL, "d944a238d9ffb4286dfd98b5")
            && matches(0x802d015eL, "d944b468d9ffb6286dfd86b5")
            && matches(0x802d017eL, "d9449008919001f86dfd76b5")
            && matches(0x802d018eL, "d9ffb22809f1c008");
        boolean captured = matches(0x802cfe26L, "d944a628d9ff90286dfd98b5")
            && matches(0x802cfe4aL, "d944b858d9ff92286dfd86b5")
            && matches(0x802cfe6aL, "d94454f8919001f86dfd76b5")
            && matches(0x802cfe7aL, "d9ff8e2809f1c008");
        if (stock == captured) {
            throw new IllegalStateException("Expected one exact shift-dispatch instruction fingerprint");
        }

        long function = stock ? 0x802cff2eL : 0x802cfc1aL;
        long selector = stock ? 0x802d0120L : 0x802cfe0cL;
        long timerLoad = stock ? 0x802d0192L : 0x802cfe7eL;
        long table = stock ? 0x801a8810L : 0x801a87d4L;
        long timer = stock ? 0x801888b2L : 0x8018888eL;
        var entry = toAddr(function);
        var shift = getFunctionAt(entry);
        if (shift == null) {
            disassemble(entry);
            shift = createFunction(entry, null);
            if (shift == null) {
                throw new IllegalStateException("Cannot create shift function at " + entry);
            }
        }
        if (shift.getSymbol().getSource() != SourceType.USER_DEFINED) {
            shift.setName("UpdateShiftRelatedControlCandidates", SourceType.USER_DEFINED);
        }
        if (matches(table, "0a12") && matches(table + 0xd2, "0a12")
                && matches(table + 0x1a4, "0a12")) {
            labelIfMapped(table, "shift_lookup_default_selector");
            labelIfMapped(table + 0xd2, "shift_lookup_selector_zero");
            labelIfMapped(table + 0x1a4, "shift_lookup_selector_one");
            labelIfMapped(timer, "shift_timer_default_selector");
            labelIfMapped(timer + 2, "shift_timer_selector_zero");
            labelIfMapped(timer + 4, "shift_timer_selector_one");
        }
        note(selector, "0 selects XDF table 2; 1 selects XDF table 3; other selects XDF table 1. UI mode mapping is not established.");
        note(timerLoad, "Three selector-specific pointers converge at this unsigned load. Timer units and physical function are unverified.");
        println("S55 shift selector annotations applied: " + (stock ? "stock" : "captured"));
    }

    private boolean matches(long address, String hex) throws Exception {
        byte[] expected = HexFormat.of().parseHex(hex);
        var memory = currentProgram.getMemory();
        return memory.contains(toAddr(address), toAddr(address + expected.length - 1)) &&
            Arrays.equals(getBytes(toAddr(address), expected.length), expected);
    }

    private void labelIfMapped(long address, String name) throws Exception {
        var at = toAddr(address);
        if (!currentProgram.getMemory().contains(at)) {
            return;
        }
        var table = currentProgram.getSymbolTable();
        for (var symbol : table.getSymbols(at)) {
            if (symbol.getName().equals(name) && symbol.getParentNamespace().isGlobal()) {
                return;
            }
        }
        table.createLabel(at, name, SourceType.USER_DEFINED);
    }

    private void note(long address, String text) {
        currentProgram.getBookmarkManager().setBookmark(toAddr(address),
            BookmarkType.NOTE, "S55 shift selector", text);
    }
}
