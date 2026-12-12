// Reapply the documented Base/CS research annotations without distributing firmware.
//@category S55

import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.ArrayDataType;
import ghidra.program.model.data.ByteDataType;
import ghidra.program.model.data.DataType;
import ghidra.program.model.data.DataTypeConflictHandler;
import ghidra.program.model.data.IntegerDataType;
import ghidra.program.model.data.PointerDataType;
import ghidra.program.model.data.ShortDataType;
import ghidra.program.model.data.Structure;
import ghidra.program.model.data.StructureDataType;
import ghidra.program.model.data.Undefined2DataType;
import ghidra.program.model.data.Undefined4DataType;
import ghidra.program.model.data.UnsignedIntegerDataType;
import ghidra.program.model.data.UnsignedShortDataType;
import ghidra.program.model.listing.BookmarkType;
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

    private static final long[] PRIORITY_TABLES = {
        0x801a5bd2L, 0x801a5c62L, 0x801a5cf2L, 0x801a5d82L,
        0x801a6538L, 0x801a65c8L, 0x801a6658L, 0x801a66e8L
    };

    private static final Object[][] FUNCTIONS = {
        {0x802653e4L, "ArbitrateCoolingRawRequest"},
        {0x802665eaL, "UpdateCoolingRawSelectorTransition"},
        {0x80261482L, "CalculateCoolingProtectionCandidates"},
        {0x800bab02L, "UpdateTypeIndexedCalibrationCandidate"},
        {0x802884b4L, "LookupSigned16CurveSigned16Axis"},
        {0x80288840L, "LookupSigned16CurveUnsigned16Axis"},
        {0x80288de6L, "FindSigned16AxisBracket"},
        {0x80287c3eL, "InterpolateUnsigned16Table2D"},
        {0x80286d32L, "LookupTable2DWithSignedAxes"},
        {0x802d128cL, "ComputeBlendedPedalMapCandidates"},
        {0x802e8c12L, "UpdateThreeStateModeSelector"},
        {0x802ea452L, "UpdateConfigurationSelectorFlags"},
        {0x802c41faL, "UpdateSelectorGatedOffsetCandidate"},
        {0x802c40d2L, "ComputeOffsetAdjustedRatioCandidate"},
        {0x802d18deL, "UpdatePedalAndMappedModeState"},
        {0x802305d4L, "InitializeShiftRelatedControlState"},
        {0x802cff2eL, "UpdateShiftRelatedControlCandidates"},
        {0x802e74f4L, "UpdateConfigurationGatedEncodedState"},
        {0x80288138L, "LookupSignedByteTable2D"},
        {0x802ebabaL, "UpdateBoostRelatedSelectorAndControls"},
        {0x80286df2L, "LookupTable2DSignedUnsignedAxes"},
        {0x80288270L, "LookupByteTableLowerBracket"},
        {0x8013a7a4L, "CopyRuntimeFlagsToControlInputs"},
        {0x80287272L, "LookupUnsigned16TableByteSigned16Axes"},
        {0x80286e52L, "LookupUnsigned8TableByteSigned16Axes"},
        {0x80287bb0L, "InterpolateUnsigned8Table2D"},
        {0x80287b30L, "InterpolateSigned16Table2D"},
        {0x802870f2L, "LookupSigned16TableSigned16Unsigned8Axes"},
        {0x8029918aL, "StoreSignedControlAxisInput"},
        {0x802cb9deL, "UpdateStateShapedControlValue"},
        {0x802ea1e6L, "NormalizeIndexedControlInputs"},
        {0x800eb0b6L, "CopyModeSelectedRangeBounds"},
        {0x800dfd20L, "AccumulateMemoryWordsViaPeripheral"},
        {0x803562d0L, "ScaleAndCapPairedControlWords"},
        {0x80356362L, "UpdateOrClearScaledControlPair"},
        {0x80289e38L, "AccumulateBoundedQ16Step"},
        {0x8012be52L, "UpdateDelayedEventInhibitAndStatus"},
        {0x8012b7dcL, "AccumulateSixChannelEventWindows"},
        {0x803104a6L, "ClassifyRatioAndSelectDiscreteIndex"},
        {0x80148998L, "ConvertSignedIndexToSentinel"},
        {0x80379230L, "DispatchSignedIndexConversion"},
        {0x80288208L, "LookupByteCellByMixedAxisBuckets"},
        {0x80288b04L, "LookupUnsignedByteCurveLowerBracket"},
        {0x80098d5aL, "ReadCircularSampleDelta"},
        {0x8009913cL, "ReadScaledCircularSampleDeltas"},
        {0x800fba34L, "AggregateCircularSampleDeltas"},
        {0x800f8856L, "ConvertSampleAggregateToBoundedRate"},
        {0x800f8894L, "UpdateSampledControlAxisFamily"},
        {0x8013a212L, "CopySelectedControlAxisAndRequestFlag"},
        {0x8013a4a6L, "CopyAlternateControlAxisInput"},
        {0x80353e00L, "DispatchControlAxisCopyOrClear"},
        {0x8033c3d4L, "UpdateControlAxisThresholdFlag"},
        {0x8012ebacL, "UpdateRuntimeTypeAndRelatedInputs"},
        {0x803550e2L, "PublishPackedConfigurationStatus"}
    };

    private static final Object[][] LABELS = {
        {0x800363a4L, "coding_block8_descriptor"},
        {0xd0003baaL, "encoded_shift_copy_source"},
        {0xd000815fL, "encoded_shift_consumer_byte"},
        {0xd0007394L, "priority_enable_latch_pointer_slot"},
        {0xd0018dfcL, "selector_type_coding_word"},
        {0x801a73c8L, "signed_control_reference_curve"},
        {0x801ac364L, "conditional_request_companion_10x12"},
        {0x801aca8cL, "signed_control_bound_curve"},
        {0x801acaa6L, "signed_control_bound_companion_curve"},
        {0x801d2c8aL, "embedded_variant_developer_label"},
        {0x801a9108L, "xdf_candidate_pedal_eco_takeoff_at"},
        {0x801a925aL, "xdf_candidate_pedal_eco_at"},
        {0x801a93acL, "xdf_candidate_pedal_eco_takeoff"},
        {0x801a94feL, "xdf_candidate_pedal_eco"},
        {0x801a9b98L, "pedal_map_blend_target_table"},
        {0x801a6a48L, "xdf_candidate_gradient_sport"},
        {0x801a6c90L, "xdf_candidate_gradient_sport_plus"},
        {0x801a6172L, "mode_other_gradient_companion_table"},
        {0x801a6c24L, "mode_3_gradient_companion_table"},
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
        {0x801ac982L, "signed_blend_weight_curve"},
        {0x801a2312L, "xdf_candidate_boost_sport_offset_6x6"},
        {0x801aed86L, "xdf_candidate_boost_sport_bias_curve"},
        {0x801aebe6L, "active_mode_to_boost_selector_map"},
        {0x801a230eL, "offset_selector_3_enable"},
        {0x801a230fL, "offset_selector_2_enable"},
        {0x801a2310L, "offset_output_rescale_enable"},
        {0x801a2311L, "offset_output_override_enable"},
        {0x801af8a4L, "xdf_candidate_turbo_i_factor"},
        {0x801af1dcL, "xdf_candidate_turbo_p_factor"},
        {0x801af292L, "xdf_candidate_turbo_d_factor"},
        {0x801afa84L, "xdf_candidate_compressor_power"},
        {0x801b541cL, "xdf_candidate_ignition_main"},
        {0x801b3e76L, "xdf_candidate_ignition_protection"},
        {0x801b37b0L, "gated_alt_signed16_cells_a_6x6"},
        {0x801b3812L, "gated_alt_signed8_cells_a_20x16"},
        {0x801b399cL, "gated_alt_signed16_cells_b_6x6"},
        {0x801b39feL, "gated_alt_signed8_cells_b_20x16"},
        {0x801b3b88L, "paired_external_axis_signed8_cells_6x6"},
        {0x801b3bacL, "paired_external_axis_unsigned16_cells_6x6"},
        {0x801ac364L, "request_companion_lookup_inverse_10x12"},
        {0x801b9d1eL, "default_request_matrix_record"},
        {0x801b9e1eL, "request_matrix_slot01_u8_16x16"},
        {0x801b9f1eL, "request_matrix_slot02_u8_16x16"},
        {0x801ba01eL, "request_matrix_slot03_u8_16x16"},
        {0x801baa45L, "request_matrix_column_knots_u8"},
        {0x801baa78L, "request_matrix_row_knots_u8"},
        {0x801baa88L, "request_record_first_u8_curve8"},
        {0x801baa99L, "request_record_second_u8_curve8"},
        {0x8018ad42L, "external_axis_unsigned16_cells_12x15"},
        {0x801a1a80L, "xdf_candidate_start_valve_lift_8x8"},
        {0x80188324L, "shared_curve_start_map_multiplier"},
        {0x8018afaeL, "cooling_candidate_selector3_curve"},
        {0x8018afc0L, "cooling_candidate_selector4_curve"},
        {0xd000babcL, "selected_cooling_candidate_with_other_writers"},
        {0xd000c690L, "cooling_active_raw_selector"},
        {0xd000c691L, "cooling_requested_raw_selector"},
        {0xd000c692L, "cooling_pending_raw_selector"},
        {0xd000c698L, "cooling_target_blend_byte"},
        {0xd000c52cL, "cooling_error_filter_q16_state"},
        {0xd000ba7cL, "cooling_previous_error_minus_filtered"},
        {0xd000ba7eL, "cooling_scheduled_raw_target_error"},
        {0xd000ba80L, "cooling_scheduled_filtered_target_error"},
        {0xd000c5a4L, "cooling_arbitrated_candidate_byte"},
        {0xd000c5a5L, "cooling_scaled_candidate_byte"},
        {0xd000c59bL, "cooling_candidate_lookup_with_other_writers"},
        {0x8018b00aL, "cooling_raw5_signed_input_threshold"},
        {0x801b3278L, "cooling_raw_to_protection_selector_codes"},
        {0x801b35cdL, "cooling_raw_to_target_selector_codes"},
        {0x8018b00cL, "cooling_raw4_signed_input_threshold"},
        {0x801aaf08L, "comfort_ramp_candidate_4x4"},
        {0x801bb6a0L, "default_directory_counter_bytes"},
        {0x801bb6a4L, "stock_calibration_subrange_additive_complement"},
        {0x801cefa0L, "conditional_directory_s16_field"},
        {0x801dbb5cL, "directory_word_copied_for_hex_formatter"},
        {0x8019a17aL, "gate_a_s16_curve6"},
        {0x8019b276L, "gate_a_halfword_matrix6x4"},
        {0x801a2c42L, "gate_a_halfword_matrix6x6_801a2c42"},
        {0x801adb36L, "gate_a_halfword_matrix6x2"},
        {0x801af762L, "gate_a_halfword_matrix6x6_801af762"},
        {0x801af842L, "gate_a_halfword_matrix6x6_801af842"},
        {0x801b9d1eL, "gate_a_external_axis_u8_grid8x8"},
        {0x801cdc40L, "gate_a_u16_matrix5x4"},
        {0xd000aca2L, "scaled_input_to_cooling_request_and_target"},
        {0x801849d4L, "conditional_accumulator_step_upper_s16"},
        {0x801849d6L, "conditional_accumulator_step_lower_s16"},
        {0xd000b5b6L, "conditionally_step_limited_accumulator_s16"},
        {0xd000b5c8L, "start_fuel_map_candidate_s16_storage"},
        {0x801a5bd2L, "state1_below_threshold_bit4_set"},
        {0x801a5cf2L, "state3_at_or_above_threshold_bit4_set"},
        {0x801a6538L, "state2_scaled_lookup_bit4_set"},
        {0x801a6658L, "state1_scaled_lookup_bit4_set"},
        {0x801ffb78L, "variant_tail_copy_source"},
        {0x801a53b8L, "control_selector_flag_lookup"},
        {0x80048404L, "bulk_accumulator_full_range_bounds"},
        {0x80048414L, "bulk_accumulator_split_range_bounds"},
        {0x801a90edL, "shift_candidate_extra_clamp_selector"},
        {0x801a72e2L, "control_selector_byte_curve"},
        {0x80188626L, "state_request_gate_mask"},
        {0x801dba8aL, "control_axis_request_threshold"}
    };

    private static final Object[][] TRACE_BOOKMARKS = {
        {0x802cd22eL, "Constructs801A73C8; signed6-knot curve via802884B4, stores[a0-18EA]. Manual axes differ from DKG/CSL; physical units unresolved."},
        {0x802d6b56L, "Constructs801AC364,10x12 halfword cells at801AC392; conflicts801AC395/397 are HIGH bytes. Configuration/sign selects companions; physical effect unresolved."},
        {0x802d7630L, "Constructs801ACAA6, paired with801ACA8C; unsigned16 axes/signed16 outputs via80288840. Conflicts801ACA8E/CAA8 are AXIS knots, not cells."},
        {0x80069992L, "Default [a9+88] -> A01B9D1E (alias801B9D1E); +300 is matrix801BA01E. 800699DE calls8006C860 with stride16 and packed column/row brackets in d4/d5. XDF AT name does not prove live activation."},
        {0x80069a34L, "Reads sibling matrix +100 or +200 via8006C860. Both branches load packed brackets D0016D9C/D0016DA8 and use stride16; D0016E98 selects the branch."},
        {0x8006955aL, "Publishes row bracket to D0016DA8. Default slot+88, record+d5a gives knots801BAA78 via8006CA28; column bracket D0016D9C comes from record+d27 (801BAA45)."},
        {0x80069386L, "Default [a9+88] record +d6a and +d7b select 8-knot byte curves at 801BAA88/AA99. Both first knots differ; 8006C55C clamps or interpolates. Follow the paired results to the blend at 800693C2."},
        {0x8007fa12L, "Third literal [a9+130] load. With extracted flag clear, 8007FA24 reads +2 for the counter compare; it does not read the integrity word at +4."},
        {0x801bb6a4L, "All 15 XML-mapped stock payloads match this additive complement for [801B9880,801BB6A4). Field-specific runtime reader not established."},
        {0x801440aaL, "[a9+30C] -> 801CEF9E in default context. Nonzero byte at +0 gates this signed halfword read at +2 and the store to D000003E."},
        {0x80367fc4L, "[a9+978] -> 801DBB58. Copies +4 as a word into C00028BC; 80368398 is a second path. 800CDCBC reads it for hexadecimal formatting."},
        {0x8036bcacL, "[a9+288]+226 gives first 16-bit count at 801CDC40; second at +228. 800C33B8 receives two axes and the cell base derived from both counts."},
        {0x802b75c8L, "Supplies 8019A17A to 802884B4: first count byte, then six halfword knots and cells."},
        {0x8024e660L, "Supplies 8019B276 to 80286DF2: 6x4 count bytes, two halfword axes, halfword cells."},
        {0x802c7e0eL, "Fallback path supplies 801A2C42 to 802873F2: 6x6 halfword table."},
        {0x8027f3fcL, "Supplies 801ADB36 to 802874B2: 6x2 halfword table."},
        {0x802ec15eL, "Supplies 801AF762 to 802873F2: 6x6 halfword table."},
        {0x802ec0c8L, "Supplies 801AF842 to 80286D32: 6x6 halfword table. Second call at 802EC0E6."},
        {0x80068b46L, "Default [a9+88] -> A01B9D1E; stride 8, both brackets from 8-knot lookups. First cell load at 8006C88E; result stored at D0017290 on this branch."},
        {0x801d2ca1L, "Competition holdout miss is index23 of developer-label text801D2C8A:38aa ASCII4,38a8 zero padding. Matches XML comment suffix, not an unexplained torque byte."},
        {0x802cd86cL, "Ghidra 12.2 p-code truncates wide MUL: fixture e0=2800. QEMU TC1797 gives d1:d0=00000c80:00000af0. Two bounded state-3 arithmetic slices pass independently; complete state-3 path not validated."},
        {0x802cbbd6L, "Stores selector bit4 at [a0-1F2]. Six EU6 controls: curve801A72E2 all1; lookup801A53B8 rows even/odd, so bit4=bool(+4B7 or +4B8). Actual coding/state unproven."},
        {0x802ccf68L, "Writes bit 4 of separate status byte [a0-0x1F0], not the table selector."},
        {0x802cd558L, "Bit 6 at [a0-0x1F3] gates threshold and bounded step updates."},
        {0x802cdb5cL, "Writes bounded signed step [a0-0x18CE] before integration into [a0-0x1880]."},
        {0x802ce5eaL, "Publishes the selected control value, floored by [a0-0x1684], at [a0-0x1868]."},
        {0x802c7712L, "Subtracts the published value from a guarded correction before clamping."},
        {0x802ea286L, "Stores +4B1: signed-source negatives become200 then9; nonnegatives cap8 or mask0. Stock mask8 acts when mode_low6=3. Physical gear encoding unverified."},
        {0x802cd5e0L, "State uses pre-reset comparison: 1 below first threshold, else 3 at/above second, else 2."},
        {0x802d383cL, "Stores saturated sum of max(0, d1-d10) and the guarded difference addend at [a0-0x164A]."},
        {0x8013afeaL, "Reads [a0-0x164A] as signed at the application a0 base; converts and exports it to 0xC0003574."},
        {0x8012e59cL, "Caps unsigned 0xC0003574 contribution before addition and final limit selection."},
        {0x8018003cL, "Stock calibration header endpoint is 0x801FFBFF; this is a range bound, not a decoded tail-field read."},
        {0x800eb1bcL, "Bulk accumulator mode-4 span includes both copied tail words; no per-field read identified."},
        {0x800eb536L, "Guarded bulk copy to 0x8087FB78 includes both conflict words; not a lookup."},
        {0x8012e5faL, "Exports the base in the second control word. Status bit 4 can substitute 0xFFFF in both words."},
        {0x80356308L, "First paired output: min(10000, (word * shared unsigned byte * 5) >> 11). Physical signal unknown."},
        {0x80356330L, "Second paired output uses the same unsigned scaling and cap on the sibling base word."},
        {0x8035634cL, "Loads shared scaling byte at record+38 through [a9+814]; default directory resolves801D9B5C, byte63 in six EU6 controls. Not proof of physical units."},
        {0x80356382L, "This wrapper writes zero to both normalized endpoints when its status bit is clear."},
        {0x800eb4e8L, "Compares the bulk accumulation against a separate record slot, not a direct read of either tail word."},
        {0x802d0ec0L, "One arbitration branch caps the signed sum from [a0-0x1758] against [a0-0x1762]."},
        {0x802d0f18L, "Stores the selected candidate, floored by [a0-0x1760], into [a0-0x175E]; physical signal unknown."},
        {0x802c780aL, "Alternate correction path updates the same Q16 state by a bounded saturating multiply-add."},
        {0x802c7818L, "Publishes the signed correction to [a0-0x1D28] via a14, set at 0x802C7418."},
        {0x802c792aL, "Stores a bounded candidate at [a0-0x1D2A], after adding and scaling the correction through [a0-0x1D26]."},
        {0x802cffa2L, "Reads the same [a0-0x1D2A] slot as the correction path can write; adds it to the published control copy."},
        {0x802d0f92L, "Reads back [a0-0x175E] indirectly through a3 set at 0x802D0F06."},
        {0x802d0fcaL, "Publishes the later candidate to [a0-0x1828]; selector 0 at 0x801A90ED enables the extra signed clamp."},
        {0x802d0fd6L, "Stores signed saturated difference of the later candidate and [a0-0x1696] into [a0-0x182A]."},
        {0x8012e562L, "Stores paired base before contribution: unsigned saturated sum of helper result and shifted table lookup."},
        {0x80148b80L, "Exports a scaled and offset form of [a0-0x1828] from its application RAM address 0xD00075D8."},
        {0x8013aaaaL, "Exports the converted [a0-0x182A] difference; 0xC000354C receives the same result."},
        {0x802d3822L, "Subtracts the original [a0-0x182A] value held in d10 before adding the guarded contribution."},
        {0x80357f20L, "Sets status bit 2 only when 0xC00035C4 equals 0xC00029FE and is below the candidate export 0xC0003BB2."},
        {0x80368df2L, "One path adds 0xC0003BB2 to a candidate and caps before this export to 0xC0003A68."},
        {0x8013a9feL, "Exports a scaled difference from 0xC0003966 and 0xC000354E to 0xD000638E; physical identity unverified."},
        {0x8034aa3aL, "Mirrors comparison status bit 2 of 0xD0000A4E as a byte at 0xC0005431."},
        {0x8032c8acL, "Status bit 2 gates the table comparison that sets bit 0 of 0xD00009E8."},
        {0x8032c9a8L, "The derived status bit 0 is one of several conditions that can set bit 0 of 0xD00009E7."},
        {0x8012c042L, "Combined inhibit D00009E7.bit2 sets bit3 and reloads byte D000070B; the alternate path holds bit3 while decrementing that counter."},
        {0x8012c07aL, "Inserts 1 into the right-shifted [a0-0x7C88] history at index D0000711 when the held inhibit is set."},
        {0x8012c10eL, "Copies the earlier D0000A74.bit4 snapshot into bit0 of packed status [a0-0x6B4E]; not a verified diagnostic identifier."},
        {0x8012c346L, "Sets D0000A74.bit6 if D0000AE6.bit7, D0000A79.bit3, or the second history low bit is set; 8012C34C clears it otherwise."},
        {0x8012b826L, "D0000A74.bit6 skips the six-channel counter/reporting body and reaches the clear of D0000AA0.bit0; not a proven manual-only path."},
        {0x8012ba10L, "Calls shared indexed reporting-state helper with handle derived from [a1-0x7E56] and channel index. Misfire-monitor interpretation remains a candidate."},
        {0x803105c4L, "Default a9+35C record801D01C8: closed ratio windows1..7; retain previous matching bucket else first match. Manual bucket7=[0,0], not globally excluded by six gears."},
        {0x80310798L, "Record+5.bit1 forced override precedes external/normal selection; off in all ten stock controls. External C0003E43 selected by D000076C.bits3/4; invalid path can produce -1."},
        {0x80148998L, "Signed C0003C57<0 becomes byte200 at D000817B, otherwise unchanged; later normalization produces special index9."},
        {0x802ccf22L, "Enable bit6 writer targets [a0-1F3] via a2 set802CCEE8; tests pointed byte through [a0-1A6C]. Nearby802CCD84 instead targets [a0-1EF]."},
        {0x800eb8c4L, "Selects a9 through root+1C context. Default directory801541DC from800483DC; +35C points801D01C8, +524/528 monitor records. Overlays/remapping not excluded."},
        {0x8033e076L, "Jump table8005D74C maps input1..15 to0,-1,0,0,1,2,3,4,5,6,7,8,9,0,0; out-of-range0. No physical gear labels assigned."},
        {0x80355384L, "Packed word bit29 comes from D000076C.bit4; bit28 earlier uses runtime comparison with4. Other packer80354EEE uses D000076C.bit3 for bit28."},
        {0x8033d938L, "Reads RAM root D0018B10+2EC: low16 F708/FB04 initializes type8/4, else1; mirrors type bits2/3 to D000076C.bits3/4. Calibration260a alone does not establish this RAM state."},
        {0x800bf6d8L, "Conditional startup zero-fill: first descriptor at 80040100 covers D0018B10+64F0 bytes, including D0018DFC. The later startup block-8 fallback can write FE01 before the type seed; special coding provenance remains open."},
        {0x801161f2L, "First startup descriptor clears [D0000020,D0018AB0), including the four-byte pointer slot D0007394 and encoded byte D000815F, but not D0018DFC. Not a nonzero pointer initializer."},
        {0x800ef542L, "Block-8 startup fallback writes 0x70 stock bytes from 80034830 to D0018DC4; D0018DFC gets low word FE01, not FB04/F708. This branch is conditional on the block reader result."},
        {0x80124c14L, "Startup indirect callback loop: descriptor 80060790 points to the 80062534 list. That invocation orders block init (8006256C), type seed (800626C0), then gated packer (8006280C)."},
        {0x80138edaL, "Copies D0003BAA to D000815F unchanged. Called from 80082C6A before the unpack and shift wrappers; upstream buffer writer still unresolved."},
        {0x80351028L, "Alternate copy of D0003BAA to D000815F, through 80350EFE when D0000ACC.bit0 is clear."},
        {0x80082746L, "Calls guarded shift-wrapper veneer after the encoded-byte copy at 80082676 and guarded unpack at 80082712. Each guarded wrapper checks D0000ACC.bit0 and D0000A25.bit0."},
        {0x80082df2L, "Calls shift-wrapper veneer after encoded-byte publication at 80082C6A and unpack at 80082D26 in this call list. Cross-task freshness unproven."},
        {0x802ccf0aL, "Reset-priority enable latch: reset if !E.bit1 or (!S.bit3 and signed16[-186E]-signed16[-187A]<signed16[-18A2]); else set if E.bit1 and (F.bit5 or E.bit3 or S.bit3); else hold. E=-1F3,F=-1EF,S=-1F0. Pointer[-1A6C] is zeroed at startup; first nonzero initializer unresolved."},
        {0x802ccdf0L, "Request gate mask80188626 is1843 in manual260a/38a8 vs1B53 in four EU6 DKG controls. Manual E.bit1=W28 and (F.bit0 or (index!=0 and !W32 and W8)) and W4 and ![-20A].bit0 and W44 and ![-1F2].bit7; Wn=bool([sp+n])."},
        {0x803550e2L, "Rebuilds packed selector source D001C1B0 only if D0000A95.bit7; otherwise republishes prior word to D0009DDC. Type comparison and copied bit4 can diverge from stale type flags."},
        {0x8012ed90L, "Type reclassification requires debounced D0002F1E==0, prior type1 and indexed status handles 231/232. Four increments then a fifth true sample set C0004EA8 from a cleared state; physical signal and scheduling unverified."},
        {0x8012ef44L, "If D0000B17.bit0 and C0004EA8, write type1 and complement FE after possible flag mirroring; this branch does not update D000076C.bits3/4. Packed selector may reflect stale flags or prior word."},
        {0x8030dbb4L, "Qualified input byte4.bit6 sets or clears D0000B17.bit0 via 803683E8/E2; input identity and scheduling unverified."},
        {0x80368934L, "Clears D0000B17.bit0 after C00043E9 reaches20; with a zero initial counter and continuously set bit this is the 21st invocation, not a measured duration."},
        {0x802cba32L, "If +4B9 and [-B86].bit1 and unsigned [-29B2]>=word80188604, use byte801A74BE instead of normalized index; six EU6 controls have threshold30 and value8. Not proof of live reachability."},
        {0x802cd65eL, "State1 with selector bit4 set reads signed table801A6658 into [-18DC]; later multiplies by unsigned lookup801A5738. Seven of the ten three-way low-byte conflicts have different manual/CS high bytes."},
        {0x802cd66aL, "State1 companion lookup801A5738: in stock CSL4911, byte-axis input11 selects a column of64 at all eight signed-axis knots. Input and scheduling reachability unproven."},
        {0x802cd73aL, "State2 companion lookup801A5696: in stock CSL4911, byte-axis input11 selects a column of64 at all eight signed-axis knots. Input and scheduling reachability unproven."}
    };

    private static final Object[][] AXIS_BOOKMARKS = {
        {0x802306b8L, "Initializes shift table selector [a0-407] to zero. Earlier store at 8023065C clears hold bit 4 and bits 0/2 of [a0-403]."},
        {0x802cfde8L, "Publishes shift selector hold in [a0-403].bit4. [a0-522].bit0 reloads byte [a0-382] to 1; a nonzero old count also holds and decrements, including 1 to 0."},
        {0x802d18f0L, "Bit 15 cannot be set by the preceding unsigned byte load from [a0+485] at 802D18EC. Normal entry reaches the bit-2 mode mapping."},
        {0x802e7528L, "Gated by [a0+4B9]; reads unsigned [a0-3233] (D000815F) and maps 129/130/132/136/144/160 to 1..6. Byte copies at 80138EDA and 80351028 read D0003BAA; its producer and physical identity remain unresolved."},
        {0x802fd264L, "Transfer review: runtime bits select two uniform 12x10 maps. Stock 260a/4911 give 5500/6500 before stateful helper80289E60 and final signed minimum at802FD2E8."},
        {0x802aea8cL, "Transfer review: signed minimum caps the preceding signed maximum. Default 260a selector1 reads80183E72; 4911 selector0 reads[a0-17CC], conditionally written by802FCB1A. Freshness is not proven."},
        {0x802c41b4L, "Transfer review: 801A2310 is 0 in 260a and 1 in4911 although offset table801A2312 is identical. The channel-dependent divide and max may change the intermediate."},
        {0x802f5ec6L, "Transfer review: signed-byte lookup at801B3E76 and store precede the 801B2F7C gate. A zero gate skips only the additional offset."},
        {0x802651d6L, "Transfer review: publishes selected/blended halfword to D000BABC. Other writers exist; matched-input comparison assumes this value reaches the consumer."},
        {0x8026626cL, "Writes requested raw selector D000C691 after arbitration. 8025D146 calls this producer before transition routine802665EA."},
        {0x80266044L, "Raw candidate 4 when signed D000ACA2 >= common threshold8018B00C or D000C68D.bit4; candidate still competes in priority arbitration."},
        {0x80266028L, "Signed D000ACA2 >= stock 8018B00A (370) raises raw 5 even with earlier flag requests clear. Active raw 4 takes the non-reset D000BB8A timer path."},
        {0x80266824L, "Active raw 4, accepted raw 5: select pending 5 then advance D000BB8A by 12000; saturation commits on tick six from zero."},
        {0x802d2a1cL, "a4 selects the 4x4 comfort ramp candidate at801AAF08 when [a0-0x860].bit2 is set, otherwise801AAF3A. Preserve the 260a axes and cells as a unit."},
        {0x80072db4L, "Default [a9+0x130] resolves through8015430C to A01BB6A0. This path reads record +2 and +0; it does not establish a reader of +4..+7."},
        {0x80354314L, "Writes source byte C0003CF0 scaled as ((15 * byte) >> 1) - 480 to D000ACA2. Same transform at80354442 and8035461C."},
        {0x80266242L, "Final unsigned maximum across packed priority/request words. Winning request byte is gated at8026625E before writing D000C691."},
        {0x8026518eL, "Signed wide product for unequal mapped targets. The bounded probe supplies the 64-bit product explicitly owing to TriCore p-code limitations."},
        {0x80266538L, "Transition commit: timer reaches FFFF, clears D000C698 and copies pending code to active D000C690. Raw selector4 maps to target code3; do not equate raw and mapped codes."},
        {0x8026166cL, "Feeds saturated D000BB5A - D000BABC to Q16 filter state D000C52C. Dispatcher8025D13C calls this consumer before the same invocation's target publisher80264EA4."},
        {0x802619c2L, "Publishes bounded aggregate D000C5A7. The accumulator byte D000C5A1 and filtered-curve byte D000C5AC compete with other inputs; target differences can be masked."},
        {0x80261bb6L, "Mapped active selector 1 with both selectors below 5 routes D000C5A7 into D000C524. Raw 4 and 5 both map to protection selector 1, despite different target codes."},
        {0x80261c7cL, "D000C5A4 selects/blends D000C524/525; 80261CCC scales to D000C5A5, then curve801B313E writes D000C59B at 80261CF6."},
        {0x80233db4L, "Clears cooling filter Q16 state D000C52C and accumulator Q16 state D000C528. Separate from raw selector reset to 11."},
        {0x802610b0L, "Adjacent early consumer can use D000BABC plus a signed stock offset, saturated; another branch picks a fixed halfword instead. Assembly does not prove which branch executes live."},
        {0x802616bcL, "Unfiltered signed target error drives table801B3216; result is passed in d5 to bounded accumulator80289E38 at802616F0."},
        {0x80283362L, "This wrapper overwrites D000BABC from stock8018AFD2 immediately before calling the 8025BE20 error/controller path; do not treat that pair as a direct consumer of the selected curve."},
        {0x8025be32L, "Reads D000BABC and subtracts it from signed D000BB5A; saturates and stores error at D000BAB2. Physical signal and final actuator response unresolved."},
        {0x802434eaL, "Gate A: six signed knots and cells at 8018FAFC, including both candidate halfwords 8018FB0C/0E."},
        {0x8024ddccL, "Gate A: conditional 6x6 signed-axis/signed-cell matrix at 8019AA9A or companion 8019AAFC; 8019AAA4 lies on the first axis."},
        {0x800bab82L, "Gate A: default a9+7AC is 801D90FE. With C0003E4C==1 and signed index 0..9, load 801D91B1+index, including 801D91B2. Other branches use type 4/8 or fallback banks."},
        {0x8004e3e4L, "Candidate encoded-byte buffer descriptor: +0 is D0003BA0, +4 is 325, reached via 80049AFC -> 8004B234 entry 10. Descriptor dispatch and source write unverified."},
        {0x8024e2acL, "Signed upper step field801849D4 pairs with lower801849D6. Path clamps the supplied step, saturating-adds D000B5B6, and stores back at8024E2C4. Catalyst-related XDF label is not a proven live role."},
        {0x8024e46cL, "Stores D000B5C8 after selecting8019A4E6 or multiplying lookups8019A5CE/8019A588 and shifting. Consumer8024D300 copies to[a0-20FE]. No physical fuel/OBD equivalence inferred."},
        {0x8033c552L, "Signed D0002F1E < [a9+930]->+16 sets D0000AC1.bit5; otherwise clear. ACC.bit0 is set to its inverse here. Default record 801DBA74+16 is 40 in six EU6 packages; overlays and scheduling unproven."},
        {0x800b3524L, "Copies signed D000282C to D0002F1E; another path at 800B42F8 does likewise. Sampling order and physical signal identity remain unverified."},
        {0x800f8bf6L, "D000283E axis candidate is produced from a sampled aggregate via 800F8856 or fallback; D000282A follows similar selection. Physical source and units not established."},
        {0x80099174L, "Assembly scales the circular sample delta returned on the stack; decompiler may incorrectly render the output as zero. Event source and timer units unverified."},
        {0x802fc5feL, "C0000260 is the first input to both 6x6 boost tables; the original XDF said g/s /3.6 here but RPM /1 for the same unconverted timing input. Boost axes now use RPM /1; physical identity remains unconfirmed."}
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

            Structure header = ensureStructure("S55TableHeader",
                new DataType[] {ByteDataType.dataType, ByteDataType.dataType},
                new String[] {"bAxis1_count", "bAxis2_count"});
            Structure axisBracket = ensureStructure("S55AxisBracket",
                new DataType[] {ByteDataType.dataType, ByteDataType.dataType, UnsignedShortDataType.dataType},
                new String[] {"bCount", "bIndex", "wFraction"});
            Structure table = ensureStructure("S55PriorityTable6x10",
                new DataType[] {header, new ArrayDataType(ShortDataType.dataType, 6, 2),
                    new ArrayDataType(ByteDataType.dataType, 10, 1),
                    new ArrayDataType(ShortDataType.dataType, 60, 2)},
                new String[] {"header", "aAxis1", "aAxis2", "aCells"});
            for (long address : PRIORITY_TABLES) {
                var existing = currentProgram.getListing().getDefinedDataAt(toAddr(address));
                if (existing == null) {
                    var created = createData(toAddr(address), table);
                    if (created == null || !created.getDataType().isEquivalent(table)) {
                        throw new IllegalStateException("Cannot create priority table at " + Long.toHexString(address));
                    }
                }
                else if (!existing.getDataType().isEquivalent(table)) {
                    throw new IllegalStateException("Conflicting data at " + Long.toHexString(address));
                }
            }

            Function lookup = getFunctionAt(toAddr(0x802870f2L));
            applySignature(lookup, new DataType[] {new PointerDataType(header),
                IntegerDataType.dataType, UnsignedIntegerDataType.dataType},
                new String[] {"table", "signed_axis_input", "byte_axis_input"},
                new String[] {"a4:4", "d4:4", "d5:4"});
            Function interpolation = getFunctionAt(toAddr(0x80287b30L));
            applySignature(interpolation, new DataType[] {new PointerDataType(ShortDataType.dataType),
                new PointerDataType(axisBracket), new PointerDataType(axisBracket)},
                new String[] {"cells", "axis1", "axis2"},
                new String[] {"a4:4", "a5:4", "a6:4"});
            applyTypedStackLocal(lookup, "axis1_bracket", -4, axisBracket);
            applyTypedStackLocal(lookup, "axis2_bracket", -8, axisBracket);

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
            applyLocal(bracket, "axis_end", "a2", 6);
            applyLocal(getFunctionAt(toAddr(0x802d18deL)), "pending_mode_ptr", "d14", 10);
            applyLocal(getFunctionAt(toAddr(0x802d18deL)), "xdf_rpm_axis_input", "d13", 16);
            applyStackLocal(getFunctionAt(toAddr(0x802d128cL)), "eco_map_output", -4, 2);
            applyStackLocal(getFunctionAt(toAddr(0x802cb9deL)), "mode_gradient_lookup", -0x18, 4);
            applyStackLocal(getFunctionAt(toAddr(0x802cb9deL)), "mode_companion_lookup", -0x1c, 4);

            for (Object[] entry : LABELS) {
                monitor.checkCancelled();
                var address = toAddr((Long) entry[0]);
                String name = (String) entry[1];
                boolean found = false;
                for (Symbol symbol : currentProgram.getSymbolTable().getSymbols(address)) {
                    if (entry[0].equals(0x801bb6a0L) &&
                            symbol.getName().equals("default_directory_counter_record_with_unresolved_tail") &&
                            symbol.getParentNamespace().isGlobal() &&
                            symbol.getSource() == SourceType.USER_DEFINED) {
                        symbol.delete();
                        continue;
                    }
                    if (name.equals(symbol.getName()) && symbol.getParentNamespace().isGlobal()) {
                        found = true;
                    }
                }
                if (!found) {
                    currentProgram.getSymbolTable().createLabel(address, name, SourceType.USER_DEFINED);
                }
            }
            for (Object[] entry : TRACE_BOOKMARKS) {
                currentProgram.getBookmarkManager().setBookmark(toAddr((Long) entry[0]),
                    BookmarkType.NOTE, "S55 priority dataflow", (String) entry[1]);
            }
            for (Object[] entry : AXIS_BOOKMARKS) {
                currentProgram.getBookmarkManager().setBookmark(toAddr((Long) entry[0]),
                    BookmarkType.NOTE, "S55 research", (String) entry[1]);
            }
            success = true;
        }
        finally {
            currentProgram.endTransaction(transaction, success);
        }
        println("S55 annotations applied. Save the program to persist them.");
    }

    private Structure ensureStructure(String name, DataType[] types, String[] names) {
        Structure expected = new StructureDataType(name, 0);
        for (int i = 0; i < types.length; i++) {
            expected.add(types[i], names[i], null);
        }
        DataType existing = currentProgram.getDataTypeManager().getDataType("/" + name);
        if (existing == null) {
            existing = currentProgram.getDataTypeManager().addDataType(expected,
                DataTypeConflictHandler.DEFAULT_HANDLER);
        }
        if (!(existing instanceof Structure actual) || actual.getLength() != expected.getLength() ||
            actual.getNumDefinedComponents() != types.length) {
            throw new IllegalStateException("Conflicting data type " + name);
        }
        for (int i = 0; i < types.length; i++) {
            var actualField = actual.getDefinedComponents()[i];
            var expectedField = expected.getDefinedComponents()[i];
            if (actualField.getOffset() != expectedField.getOffset() ||
                !names[i].equals(actualField.getFieldName()) ||
                !actualField.getDataType().isEquivalent(types[i])) {
                throw new IllegalStateException("Conflicting field in " + name + ": " + names[i]);
            }
        }
        return actual;
    }

    private void applySignature(Function function, DataType[] types, String[] names, String[] storage)
            throws Exception {
        if (!matchesSignature(function, types, names, storage)) {
            if (function.getSignatureSource() == SourceType.USER_DEFINED) {
                throw new IllegalStateException("Conflicting user-defined signature: " + function.getName());
            }
            Variable[] parameters = new Variable[types.length];
            for (int i = 0; i < types.length; i++) {
                parameters[i] = new ParameterImpl(names[i], types[i], currentProgram);
            }
            function.updateFunction("__stdcall", new ReturnParameterImpl(IntegerDataType.dataType, currentProgram),
                Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, false,
                SourceType.USER_DEFINED, parameters);
            if (!matchesSignature(function, types, names, storage)) {
                throw new IllegalStateException("Unexpected signature storage: " + function.getName());
            }
        }
    }

    private boolean matchesSignature(Function function, DataType[] types, String[] names, String[] storage) {
        if (function.getParameterCount() != types.length ||
            !function.getReturnType().isEquivalent(IntegerDataType.dataType) ||
            !"d2:4".equals(function.getReturn().getVariableStorage().toString())) {
            return false;
        }
        for (int i = 0; i < types.length; i++) {
            Variable parameter = function.getParameter(i);
            if (!names[i].equals(parameter.getName()) ||
                !parameter.getDataType().isEquivalent(types[i]) ||
                !storage[i].equals(parameter.getVariableStorage().toString())) {
                return false;
            }
        }
        return true;
    }

    private void applyTypedStackLocal(Function function, String name, int offset, DataType type)
            throws Exception {
        for (Variable local : function.getLocalVariables()) {
            if (local.isStackVariable() && local.getStackOffset() == offset) {
                if (local.getLength() != type.getLength() ||
                    (local.getSource() == SourceType.USER_DEFINED &&
                     (!name.equals(local.getName()) || !local.getDataType().isEquivalent(type)))) {
                    throw new IllegalStateException("Conflicting stack local at " + offset);
                }
                if (!local.getDataType().isEquivalent(type)) {
                    local.setDataType(type, SourceType.USER_DEFINED);
                }
                if (!name.equals(local.getName())) {
                    local.setName(name, SourceType.USER_DEFINED);
                }
                return;
            }
        }
        function.addLocalVariable(new LocalVariableImpl(name, type, offset, currentProgram),
            SourceType.USER_DEFINED);
    }

    private void applyStackLocal(Function function, String name, int stackOffset, int size)
            throws Exception {
        for (Variable local : function.getLocalVariables()) {
            if (local.isStackVariable() && local.getStackOffset() == stackOffset) {
                if (local.getLength() != size) {
                    throw new IllegalStateException("Conflicting stack local size at " + stackOffset);
                }
                if (!name.equals(local.getName())) {
                    if (local.getSource() == SourceType.USER_DEFINED) {
                        throw new IllegalStateException("Conflicting user-defined local: " + local.getName());
                    }
                    local.setName(name, SourceType.USER_DEFINED);
                }
                return;
            }
        }
        function.addLocalVariable(new LocalVariableImpl(name,
            size == 2 ? Undefined2DataType.dataType : Undefined4DataType.dataType,
            stackOffset, currentProgram), SourceType.USER_DEFINED);
    }

    private void applyLocal(Function function, String name, String register, int firstUse)
            throws Exception {
        for (Variable local : function.getLocalVariables()) {
            if (local.getRegister() != null &&
                register.equalsIgnoreCase(local.getRegister().getName()) &&
                local.getFirstUseOffset() == firstUse) {
                if (!name.equals(local.getName())) {
                    if (local.getSource() == SourceType.USER_DEFINED) {
                        throw new IllegalStateException("Conflicting user-defined local: " + local.getName());
                    }
                    local.setName(name, SourceType.USER_DEFINED);
                }
                return;
            }
        }
        function.addLocalVariable(new LocalVariableImpl(name, firstUse,
            Undefined4DataType.dataType, currentProgram.getRegister(register), currentProgram),
            SourceType.USER_DEFINED);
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
