"""Runs INSIDE Blender (blender -b --python blender_scene.py -- <folder> <width> <height>): draws the moments that the 3D Story
page exports (kits/story3d/blender.js). Reads <folder>/in_00000.json + .bin in order, writes out_00000.jpg, stops at "end".
ClipPilot's own process (blender.py) feeds it. three.js is Y-up, Blender Z-up: everything is turned once at the end."""
import base64
import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

TURN = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
GEO, INST, IMG, OBJ, MATS = {}, {}, {}, {}, {}
LIGHTS, FOG = [], {}
AIR = 1.0  # how much brighter the air is made


def matrix(a):
    return Matrix([[a[c * 4 + r] for c in range(4)] for r in range(4)])


def fog_group():
    """Shader group: far things fade into the air as on the page (exponential squared fog). The page mixes the air in after its film
    curve, Blender before it, where bright air counts for much more: so less of it, and brighter."""
    g = bpy.data.node_groups.new("air", "ShaderNodeTree")
    g.interface.new_socket("in", in_out="INPUT", socket_type="NodeSocketShader")
    g.interface.new_socket("out", in_out="OUTPUT", socket_type="NodeSocketShader")
    n, link = g.nodes, g.links.new
    i, o, d = n.new("NodeGroupInput"), n.new("NodeGroupOutput"), n.new("ShaderNodeCameraData")
    dens, sq, neg, ex, one = (n.new("ShaderNodeMath") for _ in range(5))
    dens.operation, sq.operation, neg.operation, ex.operation, one.operation = "MULTIPLY", "POWER", "MULTIPLY", "EXPONENT", "SUBTRACT"
    sq.inputs[1].default_value, neg.inputs[1].default_value, one.inputs[0].default_value = 2, -1, 1
    path, only, em, mix = n.new("ShaderNodeLightPath"), n.new("ShaderNodeMath"), n.new("ShaderNodeEmission"), n.new("ShaderNodeMixShader")
    only.operation = "MULTIPLY"
    link(d.outputs["View Distance"], dens.inputs[0]); link(dens.outputs[0], sq.inputs[0]); link(sq.outputs[0], neg.inputs[0])
    link(neg.outputs[0], ex.inputs[0]); link(ex.outputs[0], one.inputs[1])
    less = n.new("ShaderNodeMath")
    less.operation, less.inputs[1].default_value, em.inputs[1].default_value = "POWER", 1.9, AIR
    link(one.outputs[0], less.inputs[0]); link(less.outputs[0], only.inputs[0])
    link(path.outputs["Is Camera Ray"], only.inputs[1]); link(only.outputs[0], mix.inputs[0])
    link(i.outputs[0], mix.inputs[1]); link(em.outputs[0], mix.inputs[2]); link(mix.outputs[0], o.inputs[0])
    FOG.update(group=g, density=dens.inputs[1], color=em.inputs[0])


def material(it):
    key = json.dumps([it.get(k) for k in ("color", "vc", "rough", "metal", "op", "flat", "emit", "map", "alpha", "water", "dark", "under", "glow", "leaf", "lit", "shine", "two")])
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    t = m.node_tree
    n, link = t.nodes, t.links.new
    n.clear()
    out, p = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled")
    col = (*it.get("color", (1, 1, 1)), 1)
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = col, max(.05, it.get("rough", .8))
    p.inputs["Metallic"].default_value = it.get("metal", 0)
    source = None
    if it.get("vc"):
        a, mix = n.new("ShaderNodeAttribute"), n.new("ShaderNodeVectorMath")
        a.attribute_name, mix.operation = "col", "MULTIPLY"
        mix.inputs[1].default_value = col[:3]
        link(a.outputs["Color"], mix.inputs[0])
        source = mix.outputs[0]
    if it.get("map") in IMG:
        a = n.new("ShaderNodeTexImage")
        a.image = IMG[it["map"]]
        source = a.outputs["Color"]
        if it.get("alpha"):
            link(a.outputs["Alpha"], p.inputs["Alpha"])
    if source:
        link(source, p.inputs["Base Color"])
    if it.get("water"):
        k = 1 - .75 * it.get("dark", 0)
        p.inputs["Base Color"].default_value = (.05 * k, .4 * k, .55 * k, 1) if it.get("under") else (.02 * k, .25 * k, .36 * k, 1)
        p.inputs["Roughness"].default_value, p.inputs["Alpha"].default_value = .08, .5 if it.get("under") else .85
        wave, bump = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
        wave.inputs["Scale"].default_value, bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.6, .25, .15
        pos = n.new("ShaderNodeNewGeometry")
        link(pos.outputs["Position"], wave.inputs["Vector"]); link(wave.outputs[0], bump.inputs["Height"]); link(bump.outputs[0], p.inputs["Normal"])
    if it.get("flat"):  # a surface with its own light: flames, windows, eyes' highlights
        p.inputs["Base Color"].default_value = (0, 0, 0, 1)
        for link_ in list(p.inputs["Base Color"].links):
            t.links.remove(link_)
        p.inputs["Emission Strength"].default_value = 1
        if source:
            link(source, p.inputs["Emission Color"])
        else:
            p.inputs["Emission Color"].default_value = col
    elif it.get("emit"):
        p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (*it["emit"], 1), 1
    if it.get("op", 1) < 1:
        p.inputs["Alpha"].default_value = it["op"]
    if it.get("leaf"):  # blades of grass and leaves have no thickness: lit as the ground under them, or half of them would be black
        up = n.new("ShaderNodeCombineXYZ")
        up.inputs[2].default_value = 1
        link(up.outputs[0], p.inputs["Normal"])
        if source:
            link(source, p.inputs["Emission Color"])
        else:
            p.inputs["Emission Color"].default_value = col
        p.inputs["Emission Strength"].default_value = .22
    if it.get("lit") in IMG:  # lighted windows
        a = n.new("ShaderNodeTexImage")
        a.image = IMG[it["lit"]]
        link(a.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = it.get("shine", 1)
    air = n.new("ShaderNodeGroup")
    air.node_tree = FOG["group"]
    link(p.outputs[0], air.inputs[0])
    link(air.outputs[0], out.inputs[0])
    if (it.get("alpha") or it.get("water") or it.get("op", 1) < 1) and hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"  # smooth instead of grainy
    if it.get("two") == 0:  # the page looks through the back of a surface (a cave wall between camera and room)
        m.use_backface_culling = True
        if bpy.context.scene.render.engine == "CYCLES":
            side, clear, pick = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader")
            link(side.outputs["Backfacing"], pick.inputs[0]); link(air.outputs[0], pick.inputs[1]); link(clear.outputs[0], pick.inputs[2])
            link(pick.outputs[0], out.inputs[0])
    MATS[key] = m
    return m


def mesh_of(g, inst=None, dots=None, inside=False):
    pos, idx = g["pos"], g.get("idx")
    if idx is None:
        idx = np.arange(len(pos), dtype=np.uint32)
    nor, col = g.get("nor"), g.get("col")
    if inside:  # seen from within, like a cave
        idx, nor = idx[:len(idx) // 3 * 3].reshape(-1, 3)[:, ::-1].ravel(), None if nor is None else -nor
    if dots:  # every dot a small shining octahedron
        s = dots * .22
        base = np.array([[s, 0, 0], [-s, 0, 0], [0, s, 0], [0, -s, 0], [0, 0, s], [0, 0, -s]], np.float32)
        tri = np.array([0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 4, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3, 5], np.uint32)
        idx = (tri[None] + (np.arange(len(pos), dtype=np.uint32) * 6)[:, None]).ravel()
        col = np.repeat(col, 6, 0) if col is not None else None
        pos, nor = (pos[:, None] + base[None]).reshape(-1, 3), None
    if inst is not None:  # scattered copies become one mesh
        mats, cols = inst["mats"], inst.get("cols")
        n, v = len(mats), len(pos)
        rot = mats[:, :3, :3]  # rows are three.js columns
        if nor is not None:
            nn = np.einsum("vi,nij->nvj", nor, rot / np.maximum((rot ** 2).sum(2, keepdims=True), 1e-12)).reshape(-1, 3)
            nor = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        pos = (np.einsum("vi,nij->nvj", pos, rot) + mats[:, None, 3, :3]).reshape(-1, 3)
        idx = (idx[None].astype(np.int64) + (np.arange(n) * v)[:, None]).ravel()
        tint = np.repeat(cols if cols is not None else np.ones((n, 3), np.float32), v, 0)
        col = np.tile(col, (n, 1)) * tint if col is not None else tint
    me = bpy.data.meshes.new("g")
    f = len(idx) // 3
    me.vertices.add(len(pos)); me.loops.add(f * 3); me.polygons.add(f)
    me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
    me.loops.foreach_set("vertex_index", idx[:f * 3].astype(np.int32))
    me.polygons.foreach_set("loop_start", np.arange(0, f * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(f, bool))
    if col is not None:
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1), np.float32)], 1).astype(np.float32).ravel())
    if g.get("uv") is not None and inst is None and not dots:
        me.uv_layers.new().data.foreach_set("uv", g["uv"][idx[:f * 3]].astype(np.float32).ravel())
    me.update(calc_edges=True)
    if nor is not None and len(nor) == len(pos):
        me.normals_split_custom_set_from_vertices(nor.astype(np.float32))
    return me


def load(head, blob):
    def arr(ref, kind=np.float32, width=3):
        a = np.frombuffer(blob, kind, ref[1], ref[0])
        return a.reshape(-1, width) if width > 1 else a
    for k in head["drop"]:
        for store in (GEO, INST):
            store.pop(k, None)
        if k in IMG:
            bpy.data.images.remove(IMG.pop(k))
    for g in head["geos"]:
        if "image" in g:
            f = Path(bpy.app.tempdir) / (g["key"] + ".png")
            f.write_bytes(base64.b64decode(g["image"].split(",", 1)[1]))
            im = bpy.data.images.load(str(f))
            im.colorspace_settings.name = "sRGB" if g["srgb"] else "Non-Color"
            im.pack()
            IMG[g["key"]] = im
        elif "mats" in g:
            INST[g["key"]] = {"mats": arr(g["mats"], width=16).reshape(-1, 4, 4), "cols": arr(g["cols"]) if g.get("cols") else None}
        else:
            GEO[g["key"]] = {"pos": arr(g["pos"]), **{k: arr(g[k]) for k in ("nor", "col") if k in g},
                             **({"uv": arr(g["uv"], width=2)} if "uv" in g else {}), **({"idx": arr(g["idx"], np.uint32, 1)} if "idx" in g else {})}


def place(head):
    """Objects for this moment: what is still there is only moved, the rest is made new."""
    seen, coll = set(), bpy.context.scene.collection
    for i, it in enumerate(head["items"]):
        if it.get("water"):
            key = "water"
        elif it.get("dots"):
            key = ("dots", it["dots"], it["size"])
        else:
            key = (it["id"], it["geo"], it.get("inst"))
        seen.add(key)
        ob = OBJ.get(key)
        if ob is None:
            if it.get("water"):
                me = bpy.data.meshes.new("water")
                me.from_pydata([(-160, 0, 160), (160, 0, 160), (160, 0, -160), (-160, 0, -160)], [], [(0, 1, 2, 3)])
            elif it.get("dots"):
                me = mesh_of(GEO[it["dots"]], dots=it["size"])
            else:
                me = mesh_of(GEO[it["geo"]], INST.get(it.get("inst")), inside=bool(it.get("inside")))
            ob = OBJ[key] = bpy.data.objects.new("o", me)
            coll.objects.link(ob)
        if it.get("dots"):
            it = {**it, "vc": 1, "flat": 1, "color": [1, 1, 1]}
        elif it.get("inst"):
            it = {**it, "vc": 1}
        mat = material(it)
        if not ob.data.materials:
            ob.data.materials.append(mat)
        elif ob.data.materials[0] != mat:
            ob.data.materials[0] = mat
        ob.visible_shadow = bool(it.get("cast", 1)) and not it.get("water")
        ob.matrix_world = TURN @ matrix(it["m"])
    for key in [k for k in OBJ if k not in seen]:
        ob = OBJ.pop(key)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    if len(MATS) > 400:
        for key in [k for k, m in MATS.items() if not m.users]:
            bpy.data.materials.remove(MATS.pop(key))


def air_and_light(head):
    s = bpy.context.scene
    f = head.get("fog") or {"color": (0, 0, 0), "density": 0}
    FOG["density"].default_value, FOG["color"].default_value = f["density"], (*f["color"], 1)
    for ob in LIGHTS:
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.lights.remove(data)
    LIGHTS.clear()
    amb = np.zeros(3)
    for q in head["lights"]:
        c = np.array(q["color"])
        if q["type"] in ("HemisphereLight", "AmbientLight"):
            amb += (c * .6 + np.array(q.get("ground", q["color"])) * .4) * q["power"] / math.pi
            continue
        sun = q["type"] == "DirectionalLight"
        d = bpy.data.lights.new("l", "SUN" if sun else "POINT")
        d.color = [float(v) for v in c]
        d.energy = q["power"] if sun else q["power"] * 4 * math.pi
        if sun:
            d.angle = .03
            d.use_shadow = bool(q["shadow"])
        else:
            d.shadow_soft_size = .25
        ob = bpy.data.objects.new("l", d)
        s.collection.objects.link(ob)
        ob.location = TURN @ Vector(q["pos"])
        if sun:
            ob.rotation_mode = "QUATERNION"
            ob.rotation_quaternion = (TURN @ Vector(q["to"]) - ob.location).to_track_quat("-Z", "Y")
        LIGHTS.append(ob)
    W = s.world.node_tree
    n, link, sky = W.nodes, W.links.new, head["sky"]
    n.clear()
    out, mix, path, light, seen = n.new("ShaderNodeOutputWorld"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeLightPath"), n.new("ShaderNodeBackground"), n.new("ShaderNodeBackground")
    light.inputs[0].default_value = (*[float(v) for v in amb], 1)
    if "a" in sky:
        tc, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
        link(tc.outputs["Generated"], sep.inputs[0]); link(sep.outputs["Z"], ramp.inputs[0]); link(ramp.outputs[0], seen.inputs[0])
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*sky["b"], 1), (*sky["a"], 1)
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .02, .55
    else:
        seen.inputs[0].default_value = (*sky["flat"], 1)
    link(path.outputs["Is Camera Ray"], mix.inputs[0]); link(light.outputs[0], mix.inputs[1]); link(seen.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])
    s.view_settings.exposure = math.log2(max(.05, head.get("exposure", 1))) + (.35 if "Neutral" in s.view_settings.view_transform else .55)
    c = head["cam"]
    s.camera.matrix_world = TURN @ matrix(c["m"])
    s.camera.data.angle_y, s.camera.data.clip_start = math.radians(c["fov"]), c["near"]


def setup(w, h, engine):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    cam = bpy.data.cameras.new("c")
    cam.sensor_fit, cam.clip_end = "VERTICAL", 800
    s.camera = bpy.data.objects.new("c", cam)
    s.collection.objects.link(s.camera)
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 95
    engines = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
    fast = next((e for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if e in engines), None)
    if engine == "cycles" or not fast:
        r.engine = "CYCLES"
        s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, r.use_persistent_data = 12, True, 4, False
    else:
        r.engine = fast
        s.eevee.taa_render_samples = 16
        if hasattr(s.eevee, "use_raytracing"):
            s.eevee.use_raytracing = True
    for view, look in (("Khronos PBR Neutral", "None"), ("AgX", "AgX - Punchy"), ("Filmic", "High Contrast")):
        try:
            s.view_settings.view_transform = view
            s.view_settings.look = look
            break
        except TypeError:
            continue
    fog_group()


def main(folder, w, h, engine):
    setup(w, h, engine)
    i, idle = 0, time.time()
    while True:
        head = folder / f"in_{i:05d}.json"
        if not head.exists():
            if (folder / "end").exists() or time.time() - idle > 600:  # finished, or ClipPilot is gone
                return
            time.sleep(.05)
            continue
        blob = head.with_suffix(".bin")
        data = json.loads(head.read_text(encoding="utf-8"))
        load(data, blob.read_bytes())
        place(data)
        air_and_light(data)
        tmp = folder / f"tmp_{i:05d}.jpg"
        bpy.context.scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, folder / f"out_{i:05d}.jpg")
        head.unlink()
        blob.unlink()
        i, idle = i + 1, time.time()


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(Path(a[0]), int(a[1]), int(a[2]), a[3] if len(a) > 3 else "eevee")
