import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

import ghidra.app.script.GhidraScript;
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
        }
        println("S55 annotation replay validation passed");
    }

    private void verifyAnnotations() {
        Function bracket = expectFunction(0x80288de6L, "FindSigned16AxisBracket");
        expectFunction(0x802d18deL, "UpdatePedalAndMappedModeState");
        expectFunction(0x802d128cL, "ComputeBlendedPedalMapCandidates");
        expectFunction(0x802ebabaL, "UpdateBoostRelatedSelectorAndControls");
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
