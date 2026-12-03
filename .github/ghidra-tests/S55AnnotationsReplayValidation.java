import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.Structure;
import ghidra.program.model.listing.BookmarkType;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Variable;
import ghidra.program.model.symbol.Symbol;

public class S55AnnotationsReplayValidation extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected the matching full image path");
        }
        String hash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(Path.of(args[0]))));
        if (!hash.equalsIgnoreCase(currentProgram.getExecutableSHA256())) {
            throw new IllegalStateException("Saved program does not match " + args[0]);
        }

        verifyAnnotations();
        for (int i = 0; i < 2; i++) {
            runScript("S55ResearchAnnotations.java");
            verifyAnnotations();
            expectFunction(0x802cff2eL, "UpdateShiftRelatedControlCandidates");
            expectFunction(0x802870f2L, "LookupSigned16TableSigned16Unsigned8Axes");
            expectFunction(0x8029918aL, "StoreSignedControlAxisInput");
            expectFunction(0x802cb9deL, "UpdateStateShapedControlValue");
            expectFunction(0x800dfd20L, "AccumulateMemoryWordsViaPeripheral");
            expectFunction(0x803562d0L, "ScaleAndCapPairedControlWords");
            expectFunction(0x80356362L, "UpdateOrClearScaledControlPair");
            expectFunction(0x80289e38L, "AccumulateBoundedQ16Step");
            expectLabel(0x801a6538L, "state2_scaled_lookup_bit4_set");
            expectLabel(0x801ffb78L, "variant_tail_copy_source");
            expectLabel(0x80048404L, "bulk_accumulator_full_range_bounds");
            expectLabel(0x801a90edL, "shift_candidate_extra_clamp_selector");
            if (currentProgram.getBookmarkManager().getBookmark(toAddr(0x800eb1bcL),
                    BookmarkType.NOTE, "S55 priority dataflow") == null) {
                throw new AssertionError("Missing tail bulk-read bookmark");
            }
            if (currentProgram.getBookmarkManager().getBookmark(toAddr(0x8012e59cL),
                    BookmarkType.NOTE, "S55 priority dataflow") == null) {
                throw new AssertionError("Missing exported contribution consumer bookmark");
            }
            for (long address : new long[] {
                    0x80356330L, 0x8035634cL, 0x800eb4e8L, 0x802d0f18L, 0x802c792aL,
                    0x802d0fcaL, 0x8012e562L, 0x80148b80L, 0x8013aaaaL, 0x802d3822L,
                    0x80357f20L, 0x80368df2L, 0x8013a9feL, 0x8034aa3aL, 0x8032c9a8L,
                    0x8012c042L, 0x8012c07aL, 0x8012c10eL, 0x8012c346L, 0x8012b826L,
                    0x8012ba10L, 0x803105c4L, 0x80310798L, 0x80148998L,
                    0x802ccf22L, 0x800eb8c4L, 0x8033e076L, 0x80355384L}) {
                if (currentProgram.getBookmarkManager().getBookmark(toAddr(address),
                        BookmarkType.NOTE, "S55 priority dataflow") == null) {
                    throw new AssertionError("Missing priority bookmark at " + Long.toHexString(address));
                }
            }
        }
        println("S55 annotation replay validation passed");
    }

    private void verifyAnnotations() {
        expectStructure("S55TableHeader", 2, new int[] {0, 1},
            new String[] {"bAxis1_count", "bAxis2_count"}, new String[] {"byte", "byte"});
        expectStructure("S55AxisBracket", 4, new int[] {0, 1, 2},
            new String[] {"bCount", "bIndex", "wFraction"}, new String[] {"byte", "byte", "ushort"});
        expectStructure("S55PriorityTable6x10", 144, new int[] {0, 2, 14, 24},
            new String[] {"header", "aAxis1", "aAxis2", "aCells"},
            new String[] {"S55TableHeader", "short[6]", "byte[10]", "short[60]"});
        for (long address : new long[] {0x801a5bd2L, 0x801a5c62L, 0x801a5cf2L, 0x801a5d82L,
                0x801a6538L, 0x801a65c8L, 0x801a6658L, 0x801a66e8L}) {
            var data = currentProgram.getListing().getDefinedDataAt(toAddr(address));
            if (data == null || !"S55PriorityTable6x10".equals(data.getDataType().getName()) ||
                data.getLength() != 144) {
                throw new AssertionError("Missing typed priority table at " + Long.toHexString(address));
            }
        }
        Function lookup = expectFunction(0x802870f2L, "LookupSigned16TableSigned16Unsigned8Axes");
        expectSignature(lookup, new String[] {"table", "signed_axis_input", "byte_axis_input"},
            new String[] {"S55TableHeader *", "int", "uint"}, new String[] {"a4:4", "d4:4", "d5:4"});
        expectSignature(expectFunction(0x80287b30L, "InterpolateSigned16Table2D"),
            new String[] {"cells", "axis1", "axis2"},
            new String[] {"short *", "S55AxisBracket *", "S55AxisBracket *"},
            new String[] {"a4:4", "a5:4", "a6:4"});
        expectTypedStackLocal(lookup, "axis1_bracket", -4, "S55AxisBracket");
        expectTypedStackLocal(lookup, "axis2_bracket", -8, "S55AxisBracket");
        Function bracket = expectFunction(0x80288de6L, "FindSigned16AxisBracket");
        expectFunction(0x802d18deL, "UpdatePedalAndMappedModeState");
        expectFunction(0x802d128cL, "ComputeBlendedPedalMapCandidates");
        expectFunction(0x802ebabaL, "UpdateBoostRelatedSelectorAndControls");
        expectFunction(0x8012be52L, "UpdateDelayedEventInhibitAndStatus");
        expectFunction(0x8012b7dcL, "AccumulateSixChannelEventWindows");
        expectFunction(0x803104a6L, "ClassifyRatioAndSelectDiscreteIndex");
        expectFunction(0x80148998L, "ConvertSignedIndexToSentinel");
        expectFunction(0x80379230L, "DispatchSignedIndexConversion");
        expectFunction(0x80288208L, "LookupByteCellByMixedAxisBuckets");
        expectFunction(0x80288b04L, "LookupUnsignedByteCurveLowerBracket");
        expectFunction(0x80098d5aL, "ReadCircularSampleDelta");
        expectFunction(0x8009913cL, "ReadScaledCircularSampleDeltas");
        expectFunction(0x800fba34L, "AggregateCircularSampleDeltas");
        expectFunction(0x800f8856L, "ConvertSampleAggregateToBoundedRate");
        expectFunction(0x800f8894L, "UpdateSampledControlAxisFamily");
        expectFunction(0x8013a212L, "CopySelectedControlAxisAndRequestFlag");
        expectFunction(0x8013a4a6L, "CopyAlternateControlAxisInput");
        expectFunction(0x80353e00L, "DispatchControlAxisCopyOrClear");
        expectFunction(0x8033c3d4L, "UpdateControlAxisThresholdFlag");
        expectFunction(0x8012ebacL, "UpdateRuntimeTypeAndRelatedInputs");
        expectFunction(0x803550e2L, "PublishPackedConfigurationStatus");
        for (long address : new long[] {
                0x8033c552L, 0x800b3524L, 0x800f8bf6L, 0x80099174L, 0x802fc5feL}) {
            if (currentProgram.getBookmarkManager().getBookmark(toAddr(address),
                    BookmarkType.NOTE, "S55 research") == null) {
                throw new AssertionError("Missing axis research bookmark at " + Long.toHexString(address));
            }
        }
        if (!currentProgram.getBookmarkManager().getBookmark(toAddr(0x802fc5feL),
                BookmarkType.NOTE, "S55 research").getComment().contains("Boost axes now use RPM /1")) {
            throw new AssertionError("Missing corrected boost-axis annotation");
        }
        expectLabel(0x801a72e2L, "control_selector_byte_curve");
        expectLabel(0x80188626L, "state_request_gate_mask");
        expectLabel(0x801dba8aL, "control_axis_request_threshold");
        String[] bookmarkFragments = {
            "curve801A72E2 all1", "default directory resolves801D9B5C",
            "low16 F708/FB04", "Reset-priority enable latch",
            "Request gate mask80188626", "only if D0000A95.bit7",
            "debounced D0002F1E==0", "does not update D000076C.bits3/4",
            "input byte4.bit6", "21st invocation",
            "use byte801A74BE", "different manual/CS high bytes",
            "byte-axis input11 selects a column of64",
            "byte-axis input11 selects a column of64"
        };
        long[] bookmarkAddresses = {
            0x802cbbd6L, 0x8035634cL, 0x8033d938L, 0x802ccf0aL,
            0x802ccdf0L, 0x803550e2L, 0x8012ed90L, 0x8012ef44L,
            0x8030dbb4L, 0x80368934L, 0x802cba32L, 0x802cd65eL,
            0x802cd66aL, 0x802cd73aL
        };
        for (int i = 0; i < bookmarkAddresses.length; i++) {
            var bookmark = currentProgram.getBookmarkManager().getBookmark(
                toAddr(bookmarkAddresses[i]), BookmarkType.NOTE, "S55 priority dataflow");
            if (bookmark == null || !bookmark.getComment().contains(bookmarkFragments[i])) {
                throw new AssertionError("Missing updated selector/enable evidence bookmark");
            }
        }
        expectLabel(0x801a9108L, "xdf_candidate_pedal_eco_takeoff_at");
        expectLabel(0x801a2312L, "xdf_candidate_boost_sport_offset_6x6");
        expectLabel(0x801b541cL, "xdf_candidate_ignition_main");
        if (bracket.getParameterCount() != 3 ||
            !"uint".equals(bracket.getReturnType().getName()) ||
            !"d2:4".equals(bracket.getReturn().getVariableStorage().toString())) {
            throw new AssertionError("Unexpected axis bracket return or parameter count");
        }
        String[] names = {"axis_values", "axis_count", "input_value"};
        String[] types = {"short *", "int", "int"};
        String[] storage = {"a4:4", "d4:4", "d5:4"};
        for (int i = 0; i < names.length; i++) {
            Variable parameter = bracket.getParameter(i);
            if (!names[i].equals(parameter.getName()) ||
                !types[i].equals(parameter.getDataType().getDisplayName()) ||
                !storage[i].equals(parameter.getVariableStorage().toString())) {
                throw new AssertionError("Unexpected axis bracket parameter " + i);
            }
        }
        expectRegisterLocal(bracket, "axis_end", "a2", 6);
        Function mode = getFunctionAt(toAddr(0x802d18deL));
        expectRegisterLocal(mode, "pending_mode_ptr", "d14", 10);
        expectRegisterLocal(mode, "xdf_rpm_axis_input", "d13", 16);
        expectStackLocal(getFunctionAt(toAddr(0x802d128cL)), "eco_map_output", -4, 2);
        Function gradient = getFunctionAt(toAddr(0x802cb9deL));
        expectStackLocal(gradient, "mode_gradient_lookup", -0x18, 4);
        expectStackLocal(gradient, "mode_companion_lookup", -0x1c, 4);
    }

    private void expectStructure(String name, int size, int[] offsets, String[] names, String[] types) {
        var type = currentProgram.getDataTypeManager().getDataType("/" + name);
        if (!(type instanceof Structure structure) || structure.getLength() != size ||
            structure.getNumDefinedComponents() != offsets.length) {
            throw new AssertionError("Unexpected structure " + name);
        }
        var fields = structure.getDefinedComponents();
        for (int i = 0; i < offsets.length; i++) {
            if (fields[i].getOffset() != offsets[i] || !names[i].equals(fields[i].getFieldName()) ||
                !types[i].equals(fields[i].getDataType().getDisplayName())) {
                throw new AssertionError("Unexpected field " + name + "." + names[i]);
            }
        }
    }

    private void expectSignature(Function function, String[] names, String[] types, String[] storage) {
        if (function.getParameterCount() != names.length ||
            !"int".equals(function.getReturnType().getName()) ||
            !"d2:4".equals(function.getReturn().getVariableStorage().toString())) {
            throw new AssertionError("Unexpected signature: " + function.getName());
        }
        for (int i = 0; i < names.length; i++) {
            Variable parameter = function.getParameter(i);
            if (!names[i].equals(parameter.getName()) ||
                !types[i].equals(parameter.getDataType().getDisplayName()) ||
                !storage[i].equals(parameter.getVariableStorage().toString())) {
                throw new AssertionError("Unexpected parameter " + i + " of " + function.getName());
            }
        }
    }

    private void expectTypedStackLocal(Function function, String name, int offset, String type) {
        for (Variable local : function.getLocalVariables()) {
            if (local.isStackVariable() && local.getStackOffset() == offset &&
                name.equals(local.getName()) && type.equals(local.getDataType().getName()) &&
                local.getLength() == 4) {
                return;
            }
        }
        throw new AssertionError("Missing typed stack local " + name);
    }

    private Function expectFunction(long address, String name) {
        Function function = getFunctionAt(toAddr(address));
        if (function == null || !name.equals(function.getName())) {
            throw new AssertionError("Missing annotated function " + name);
        }
        return function;
    }

    private void expectLabel(long address, String name) {
        for (Symbol symbol : currentProgram.getSymbolTable().getSymbols(toAddr(address))) {
            if (name.equals(symbol.getName()) && symbol.getParentNamespace().isGlobal()) {
                return;
            }
        }
        throw new AssertionError("Missing annotated label " + name);
    }

    private void expectRegisterLocal(Function function, String name, String register, int firstUse) {
        if (function != null) {
            for (Variable local : function.getLocalVariables()) {
                if (name.equals(local.getName()) && local.getRegister() != null &&
                    register.equalsIgnoreCase(local.getRegister().getName()) &&
                    local.getFirstUseOffset() == firstUse) {
                    return;
                }
            }
        }
        throw new AssertionError("Missing register local " + name);
    }

    private void expectStackLocal(Function function, String name, int offset, int size) {
        if (function != null) {
            for (Variable local : function.getLocalVariables()) {
                if (name.equals(local.getName()) && local.isStackVariable() &&
                    local.getStackOffset() == offset && local.getLength() == size) {
                    return;
                }
            }
        }
        throw new AssertionError("Missing stack local " + name);
    }
}
