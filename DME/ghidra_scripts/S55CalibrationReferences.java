//@category S55

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Function;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.pcode.Varnode;
import ghidra.program.model.symbol.Reference;

public class S55CalibrationReferences extends GhidraScript {
    private static final long DEFAULT_DIRECTORY = 0x801541dcL;
    private static final int DIRECTORY_BYTES = 0x272 * 4;

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2 || args.length > 4 ||
                (args.length == 4 && !args[3].equals("resolved-loads"))) {
            throw new IllegalArgumentException(
                "Expected full image, output CSV, optional hex start:end,... ranges and resolved-loads");
        }
        boolean resolvedLoads = args.length == 4;
        byte[] image = Files.readAllBytes(Path.of(args[0]));
        String hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(image));
        if (image.length != 0x400000 ||
            !(hash.equals("c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2") ||
              hash.equals("18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89"))) {
            throw new IllegalArgumentException("Expected an exact stock Base or CSL reference");
        }
        byte[] loaded = new byte[image.length];
        if (currentProgram.getMemory().getBytes(toAddr(0x80000000L), loaded) != loaded.length ||
            !java.util.Arrays.equals(image, loaded)) {
            throw new IllegalStateException("Loaded program memory differs from the reference");
        }
        List<String> rows = new ArrayList<>();
        rows.add("target,source,function,instruction,reference_type,image_sha256");
        AddressSet filter = new AddressSet();
        for (String span : (args.length >= 3 ? args[2] : "80180000:80200000").split(",")) {
            String[] bounds = span.split(":");
            if (bounds.length != 2) {
                throw new IllegalArgumentException("Expected start:end with exclusive end");
            }
            long first = Long.parseLong(bounds[0], 16), last = Long.parseLong(bounds[1], 16);
            if (first < 0x80180000L || last > 0x80200000L || first >= last) {
                throw new IllegalArgumentException("Invalid calibration range: " + span);
            }
            filter.addRange(toAddr(first), toAddr(last - 1));
        }
        var destinations = currentProgram.getReferenceManager().getReferenceDestinationIterator(
            filter, true);
        while (destinations.hasNext()) {
            monitor.checkCancelled();
            Address target = destinations.next();
            for (Reference reference : currentProgram.getReferenceManager().getReferencesTo(target)) {
                Address source = reference.getFromAddress();
                Function function = currentProgram.getFunctionManager().getFunctionContaining(source);
                var instruction = currentProgram.getListing().getInstructionAt(source);
                rows.add(String.join(",", field("0x" + target), field("0x" + source),
                    field(function == null ? "" : function.getName()),
                    field(instruction == null ? "" : instruction.toString()),
                    field(reference.getReferenceType().toString()), field(hash)));
            }
        }
        Map<Varnode, Long> constants = new HashMap<>();
        var a9 = currentProgram.getRegister("a9");
        Varnode directoryBase = new Varnode(a9.getAddress(), a9.getMinimumByteSize());
        var instructions = currentProgram.getListing().getInstructions(true);
        Address previousEnd = null;
        boolean foundCurveConstruction = false;
        while (instructions.hasNext()) {
            monitor.checkCancelled();
            var instruction = instructions.next();
            if (!instruction.getAddress().equals(previousEnd) ||
                currentProgram.getFunctionManager().getFunctionAt(instruction.getAddress()) != null ||
                currentProgram.getReferenceManager().getReferencesTo(instruction.getAddress()).hasNext()) {
                constants.clear();
                if (resolvedLoads) {
                    constants.put(directoryBase, DEFAULT_DIRECTORY);
                }
            }
            Map<Varnode, Long> temporaries = new HashMap<>();
            boolean internalBranch = java.util.Arrays.stream(instruction.getPcode()).anyMatch(op ->
                op.getOpcode() == PcodeOp.CBRANCH || op.getOpcode() == PcodeOp.BRANCH ||
                op.getOpcode() == PcodeOp.BRANCHIND);
            if (internalBranch) {
                if (resolvedLoads && instruction.getFlowType().isJump() &&
                        instruction.getFlowType().isConditional() && instruction.hasFallthrough()) {
                    for (PcodeOp op : instruction.getPcode()) {
                        Varnode output = op.getOutput();
                        if (output != null && output.isRegister()) {
                            forgetOverlaps(constants, output);
                        }
                    }
                    previousEnd = instruction.getFallThrough();
                    continue;
                }
                constants.clear();
                previousEnd = null;
                continue;
            }
            for (PcodeOp op : instruction.getPcode()) {
                Varnode output = op.getOutput();
                if (output == null) {
                    continue;
                }
                Long first = value(op.getInput(0), constants, temporaries);
                Long second = op.getNumInputs() < 2 ? null :
                    value(op.getInput(1), constants, temporaries);
                Long result = switch (op.getOpcode()) {
                    case PcodeOp.COPY -> first;
                    case PcodeOp.INT_ADD -> first == null || second == null ? null : first + second;
                    case PcodeOp.INT_SUB -> first == null || second == null ? null : first - second;
                    case PcodeOp.INT_LEFT -> first == null || second == null ? null : first << second;
                    case PcodeOp.LOAD -> resolvedLoads ?
                        resolveLoad(second, output.getSize(), instruction, image, filter, rows, hash) : null;
                    default -> null;
                };
                Map<Varnode, Long> destination = output.isRegister() ? constants : temporaries;
                forgetOverlaps(destination, output);
                if (result != null && output.getSize() <= 4) {
                    result &= (1L << (output.getSize() * 8)) - 1;
                    destination.put(output, result);
                    if (output.isRegister() && result == 0x801a73c8L &&
                        instruction.getAddress().getOffset() == 0x802cd22eL) {
                        foundCurveConstruction = true;
                    }
                    if (output.isRegister() && result >= 0x80180000L && result < 0x80200000L) {
                        if (!filter.contains(toAddr(result))) {
                            continue;
                        }
                        Function function = currentProgram.getFunctionManager()
                            .getFunctionContaining(instruction.getAddress());
                        rows.add(String.join(",", field(String.format("0x%08x", result)),
                            field("0x" + instruction.getAddress()),
                            field(function == null ? "" : function.getName()),
                            field(instruction.toString()), field("STRAIGHT_LINE_CONSTANT"),
                            field(hash)));
                    }
                }
            }
            previousEnd = instruction.getMaxAddress().next();
            if (!instruction.getFlowType().isFallthrough()) {
                constants.clear();
            }
        }
        if (!foundCurveConstruction) {
            throw new IllegalStateException("Known movh.a/lea curve construction was not recovered");
        }
        Files.write(Path.of(args[1]), rows, StandardCharsets.UTF_8);
        println("PASS: verified stock memory; exported " + (rows.size() - 1) +
            " calibration references/constants (not a complete computed-reference analysis)");
    }

    private void forgetOverlaps(Map<Varnode, Long> constants, Varnode output) {
        constants.keySet().removeIf(node ->
            node.getAddress().getAddressSpace().equals(output.getAddress().getAddressSpace()) &&
            node.getOffset() < output.getOffset() + output.getSize() &&
            output.getOffset() < node.getOffset() + node.getSize());
    }

    private Long resolveLoad(Long address, int width, ghidra.program.model.listing.Instruction instruction,
            byte[] image, AddressSet filter, List<String> rows, String hash) {
        if (address == null) {
            return null;
        }
        long offset = (address & 0xdfffffffL) - DEFAULT_DIRECTORY;
        if (width == 4 && offset >= 0 && offset < DIRECTORY_BYTES && offset % 4 == 0) {
            int index = (int) (DEFAULT_DIRECTORY - 0x80000000L + offset);
            long pointer = Integer.toUnsignedLong(java.nio.ByteBuffer.wrap(image, index, 4)
                .order(java.nio.ByteOrder.LITTLE_ENDIAN).getInt());
            long normalized = pointer & 0xdfffffffL;
            return normalized >= 0x80180000L && normalized < 0x80200000L ? pointer : null;
        }
        long target = address & 0xdfffffffL;
        if (target >= 0x80180000L && target + width <= 0x80200000L &&
                filter.intersects(toAddr(target), toAddr(target + width - 1))) {
            Function function = currentProgram.getFunctionManager().getFunctionContaining(
                instruction.getAddress());
            rows.add(String.join(",", field(String.format("0x%08x", target)),
                field("0x" + instruction.getAddress()), field(function == null ? "" : function.getName()),
                field(instruction.toString()), field("CONTEXT_LOAD_" + width), field(hash)));
        }
        return null;
    }

    private Long value(Varnode node, Map<Varnode, Long> registers, Map<Varnode, Long> temporaries) {
        if (node.isConstant()) {
            return node.getOffset();
        }
        return (node.isRegister() ? registers : temporaries).get(node);
    }

    private String field(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
