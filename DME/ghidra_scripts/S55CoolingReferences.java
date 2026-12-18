import ghidra.app.script.GhidraScript;

public class S55CoolingReferences extends GhidraScript {
    @Override
    public void run() throws Exception {
        for (long value : new long[] {
            0xd000c690L, 0xd000c691L, 0xd000c692L, 0xd000c698L, 0xd000babcL, 0xd000bab2L,
            0xd000babaL, 0xd000bac0L, 0xd000babeL, 0xd000bb5aL,
            0xd000ba7cL, 0xd000ba7eL, 0xd000ba80L, 0xd000c524L, 0xd000c525L,
            0xd000c5a4L, 0xd000c5a5L, 0xd000c59bL, 0x8018b00aL, 0x801b3278L,
            0xd000c528L, 0xd000c52cL, 0xd000c5a1L, 0xd000c5a7L, 0xd000c5acL, 0xc000330aL,
            0xd000aca2L, 0xd000c68dL, 0xd001b82cL, 0x8018afaeL, 0x8018b00cL,
            0x80264ea4L, 0x80283de4L, 0x80234532L, 0x80283dceL
        }) {
            var target = toAddr(value);
            for (var ref : getReferencesTo(target)) {
                var source = ref.getFromAddress();
                var instruction = getInstructionAt(source);
                var function = getFunctionContaining(source);
                println(target + " " + source + " " + ref.getReferenceType() + " " +
                    (function == null ? "-" : function.getEntryPoint()) + " " + instruction);
            }
        }
    }
}
