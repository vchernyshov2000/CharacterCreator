"""Internal shape weights driven by the artist's animatable shape channels."""
# A channel may be multiplied by another channel after a smooth activation ramp.
# The same table is exported with the standalone character library.
RULES={
    "auto_thorax": dict(source="frame",start=0.,end=.87),
    "auto_chest_volume": dict(source="frame",start=0.,end=.87,multiply="chest"),
    "auto_pec_volume": dict(source="frame",start=0.,end=.87,multiply="pectorals"),
}

def weights(params):
    for name,rule in RULES.items():
        t=max(0.,min(1.,(params[rule["source"]]-rule["start"])/(rule["end"]-rule["start"])))
        yield name,t*t*(3.-2.*t)*(params[rule["multiply"]] if "multiply" in rule else 1.)

def bind(obj,source):
    if obj.get("cc_chest_drivers"): return
    keys=obj.data.shape_keys
    for name,rule in RULES.items():
        key=keys.key_blocks.get(name)
        if key is None: continue
        driver=key.driver_add("value").driver
        driver.type="SCRIPTED"
        def channel(var_name,channel_name):
            var=driver.variables.new(); var.name=var_name; var.type="SINGLE_PROP"
            target=var.targets[0]; target.id_type="KEY"; target.id=source
            target.data_path=source.key_blocks[channel_name].path_from_id("value")
        channel("base",rule["source"])
        expr=f"smoothstep({rule['start']},{rule['end']},base)"
        if "multiply" in rule:
            channel("dial",rule["multiply"]); expr+="*dial"
        driver.expression=expr
    obj["cc_chest_drivers"]=True
