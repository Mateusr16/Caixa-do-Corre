# Renderiza quadros das acoes MB_* (EEVEE) e monta uma folha por clipe, pra conferir as poses.
# blender -b Motoboy_Caixa_do_Corre_v4.blend --python render_v4.py -- --out pasta [--clips Pulo,Feliz] [--view 34|side|face|back] [--n 8]
import bpy, os, sys, json
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {a[i][2:]: a[i + 1] for i in range(0, len(a) - 1, 2) if a[i].startswith("--")}
OUT = os.path.abspath(opt.get("out", os.path.join(os.path.dirname(bpy.data.filepath), "previa_v4")))
os.makedirs(OUT, exist_ok=True)
VIEWS = {"34": ((2.0, -4.6, 1.4), (0, 0, 0.98), 62), "side": ((5.0, -0.2, 1.2), (0, 0, 0.98), 60),
         "face": ((0.45, -2.2, 1.72), (0, 0, 1.66), 90), "back": ((-2.0, 4.6, 1.4), (0, 0, 0.98), 62),
         "front": ((0.0, -5.0, 1.3), (0, 0, 0.98), 60)}
sc = bpy.context.scene
ARM = bpy.data.objects["Esqueleto_Motoboy"]
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = int(opt.get("w", 260)), int(opt.get("h", 340))
sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("prev"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg is None:
    nt = w.node_tree; bg = nt.nodes.new("ShaderNodeBackground"); wo = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], wo.inputs[0])
bg.inputs[0].default_value = (0.62, 0.66, 0.74, 1); bg.inputs[1].default_value = 1.2
for rot, e in (((0.9, 0.15, -0.5), 2.5), ((1.2, 0, 2.6), 1.2), ((1.25, 0, 0.35), 2.5)):
    l = bpy.data.objects.new("prev_sun", bpy.data.lights.new("prev_sun", "SUN")); l.data.energy = e; l.rotation_euler = rot
    sc.collection.objects.link(l)
cam = bpy.data.objects.new("prev_cam", bpy.data.cameras.new("prev_cam")); sc.collection.objects.link(cam); sc.camera = cam
pos, tgt, lens = VIEWS[opt.get("view", "34")]
cam.location = Vector(pos); cam.data.lens = lens
cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
# chao (sombra de contato ajuda a ver se o pe flutua)
bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 0)); fl = bpy.context.active_object
m = bpy.data.materials.new("prev_chao"); m.diffuse_color = (0.5, 0.52, 0.56, 1); fl.data.materials.append(m)
if m.node_tree and m.node_tree.nodes.get("Principled BSDF"):
    m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.5, 0.52, 0.56, 1)


def montage(paths, out, cols):
    ims = [bpy.data.images.load(p) for p in paths]
    W, H = ims[0].size; rows = (len(ims) + cols - 1) // cols
    big = [0.0] * (W * cols * H * rows * 4)
    for i, im in enumerate(ims):
        px = list(im.pixels); c = i % cols; r = rows - 1 - i // cols
        for y in range(H):
            o = ((r * H + y) * W * cols + c * W) * 4; big[o:o + W * 4] = px[y * W * 4:(y + 1) * W * 4]
    img = bpy.data.images.new("folha", W * cols, H * rows); img.pixels = big
    img.filepath_raw = out; img.file_format = "PNG"; img.save()
    for im in ims: bpy.data.images.remove(im)


def use(act):
    ARM.animation_data.action = act
    if act.slots:
        ARM.animation_data.action_slot = act.slots[0]


if opt.get("shots"):  # --shots Feliz:0,Triste:20 -> uma folha so
    paths = []
    for s in opt["shots"].split(","):
        nm, f = s.split(":"); use(bpy.data.actions["MB_" + nm]); sc.frame_set(int(f))
        p = os.path.join(OUT, "shot_%s_%s.png" % (nm, f)); sc.render.filepath = p
        bpy.ops.render.render(write_still=True); paths.append(p)
    montage(paths, os.path.join(OUT, "folha_shots_%s.png" % opt.get("view", "34")), min(len(paths), int(opt.get("cols", 8))))
    print("FOLHA shots")
    raise SystemExit
clips = opt.get("clips")
acts =[x for x in bpy.data.actions if x.name.startswith("MB_") and (not clips or x.name[3:] in clips.split(","))]
n = int(opt.get("n", 8))
for act in acts:
    ARM.animation_data.action = act
    if act.slots:
        ARM.animation_data.action_slot = act.slots[0]
    f0, f1 = int(act.frame_start), int(act.frame_end)
    frames = opt.get("frames")
    frames = [int(x) for x in frames.split(",")] if frames else sorted({round(f0 + (f1 - f0) * i / (n - 1)) for i in range(n)})
    paths = []
    for f in frames:
        sc.frame_set(f)
        p = os.path.join(OUT, "%s_%03d.png" % (act.name, f)); sc.render.filepath = p
        bpy.ops.render.render(write_still=True); paths.append(p)
    montage(paths, os.path.join(OUT, "folha_%s_%s.png" % (act.name, opt.get("view", "34"))), min(len(paths), int(opt.get("cols", 8))))
    print("FOLHA", act.name, frames)
