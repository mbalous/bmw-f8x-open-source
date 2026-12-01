// Reapply the documented Base/CS research annotations without distributing firmware.
//@category S55

import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.IntegerDataType;
import ghidra.program.model.data.PointerDataType;
import ghidra.program.model.data.ShortDataType;
import ghidra.program.model.data.Undefined4DataType;
import ghidra.program.model.data.UnsignedIntegerDataType;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.LocalVariableImpl;
import ghidra.program.model.listing.ParameterImpl;
import ghidra.program.model.listing.ReturnParameterImpl;
import ghidra.program.model.listing.Variable;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.Symbol;

public class S55ResearchAnnotations extends GhidraScript {
    private static final String BASE_SHA =
        "c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2";
    private static final String CS_SHA =
        "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89";

    private static final Object[][] FUNCTIONS = {
        {0x80288de6L, "FindSigned16AxisBracket"},
        {0x80287c3eL, "InterpolateUnsigned16Table2D"},
        {0x80286d32L, "LookupTable2DWithSignedAxes"},
        {0x802d128cL, "ComputeBlendedPedalMapCandidates"},
        {0x802e8c12L, "UpdateThreeStateModeSelector"},
        {0x802ea452L, "UpdateConfigurationSelectorFlags"}
    };

    private static final Object[][] LABELS = {
        {0x801a9650L, "xdf_candidate_pedal_sport_takeoff"},
        {0x801a97a2L, "xdf_candidate_pedal_sport"},
        {0x801a98f4L, "xdf_candidate_pedal_comfort_takeoff"},
        {0x801a9a46L, "xdf_candidate_pedal_comfort"},
        {0x801ac63aL, "forum_ref_efficient_manual_10x6"},
        {0x801ac5a0L, "forum_ref_efficient_auto_10x6"},
        {0x801abec0L, "forum_ref_sport_auto_10x6"},
        {0x801abf5aL, "forum_ref_sport_manual_10x6"},
        {0x801abb84L, "selector_blend_target_table"},
        {0x801abad0L, "selector_blend_step_table"},
        {0x801a9fa4L, "mode_selector_code_map"},
        {0x801ac982L, "signed_blend_weight_curve"}
    };

    @Override
    public void run() throws Exception {
        String sha = currentProgram.getExecutableSHA256();
        if ((!BASE_SHA.equalsIgnoreCase(sha) && !CS_SHA.equalsIgnoreCase(sha)) ||
            !"tricore:LE:32:default".equals(currentProgram.getLanguageID().toString()) ||
            currentProgram.getImageBase().getOffset() != 0x80000000L) {
            throw new IllegalStateException("Expected a matching Base/CS import, TriCore language, and image base 0x80000000");
        }

        int transaction = currentProgram.startTransaction("Apply S55 research annotations");
        boolean success = false;
        try {
            for (Object[] entry : FUNCTIONS) {
                monitor.checkCancelled();
                Function function = getFunctionAt(toAddr((Long) entry[0]));
                String name = (String) entry[1];
                if (function == null) {
                    throw new IllegalStateException("Missing analyzed function at " + entry[0]);
                }
                if (!name.equals(function.getName())) {
                    if (function.getSymbol().getSource() == SourceType.USER_DEFINED) {
                        throw new IllegalStateException("Conflicting user function name: " + function.getName());
                    }
                    function.setName(name, SourceType.USER_DEFINED);
                }
            }

            Function bracket = getFunctionAt(toAddr(0x80288de6L));
            if (!matchesBracketSignature(bracket)) {
                if (bracket.getSignatureSource() == SourceType.USER_DEFINED) {
                    throw new IllegalStateException("Conflicting user-defined axis bracket signature");
                }
                Variable result = new ReturnParameterImpl(UnsignedIntegerDataType.dataType, currentProgram);
                Variable[] parameters = {
                    new ParameterImpl("axis_values", new PointerDataType(ShortDataType.dataType), currentProgram),
                    new ParameterImpl("axis_count", IntegerDataType.dataType, currentProgram),
                    new ParameterImpl("input_value", IntegerDataType.dataType, currentProgram)
                };
                bracket.updateFunction("__stdcall", result,
                    Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, false,
                    SourceType.USER_DEFINED, parameters);
                if (!matchesBracketSignature(bracket)) {
                    throw new IllegalStateException("Axis bracket signature has unexpected types or register storage");
                }
            }
            boolean foundLocal = false;
            for (Variable local : bracket.getLocalVariables()) {
                if (local.getRegister() != null && "a2".equalsIgnoreCase(local.getRegister().getName()) &&
                    local.getFirstUseOffset() == 6) {
                    foundLocal = true;
                    if (!"axis_end".equals(local.getName())) {
                        if (local.getSource() == SourceType.USER_DEFINED) {
                            throw new IllegalStateException("Conflicting user-defined local: " + local.getName());
                        }
                        local.setName("axis_end", SourceType.USER_DEFINED);
                    }
                }
            }
            if (!foundLocal) {
                bracket.addLocalVariable(new LocalVariableImpl("axis_end", 6,
                    Undefined4DataType.dataType, currentProgram.getRegister("a2"), currentProgram),
                    SourceType.USER_DEFINED);
            }

            for (Object[] entry : LABELS) {
                monitor.checkCancelled();
                var address = toAddr((Long) entry[0]);
                String name = (String) entry[1];
                boolean found = false;
                for (Symbol symbol : currentProgram.getSymbolTable().getSymbols(address)) {
                    if (name.equals(symbol.getName()) && symbol.getParentNamespace().isGlobal()) {
                        found = true;
                    }
                }
                if (!found) {
                    currentProgram.getSymbolTable().createLabel(address, name, SourceType.USER_DEFINED);
                }
            }
            success = true;
        }
        finally {
            currentProgram.endTransaction(transaction, success);
        }
        println("S55 annotations applied. Save the program to persist them.");
    }

    private boolean matchesBracketSignature(Function function) {
        if (function.getParameterCount() != 3 ||
            !"uint".equals(function.getReturnType().getName()) ||
            !"d2:4".equals(function.getReturn().getVariableStorage().toString())) {
            return false;
        }
        String[] names = {"axis_values", "axis_count", "input_value"};
        String[] types = {"short *", "int", "int"};
        String[] storage = {"a4:4", "d4:4", "d5:4"};
        for (int i = 0; i < names.length; i++) {
            var parameter = function.getParameter(i);
            if (!names[i].equals(parameter.getName()) ||
                !types[i].equals(parameter.getDataType().getDisplayName()) ||
                !storage[i].equals(parameter.getVariableStorage().toString())) {
                return false;
            }
        }
        return true;
    }
}
