"""Single custom screw, genuine free-body contact in the event tabletop cell."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import mujoco as mj
from PIL import Image

ENGINE = Path.home() / ".local/share/realitycheck/event-pack/engine"
sys.path.insert(0, str(ENGINE))
from rc_engine.tasks import tabletop as tb

def scene(dx=0.,dy=0.,angle=0.):
    spec = tb.robot_spec()
    tb._room(spec)
    tb.add_fixture(spec, tb.FIXTURE_SPEC, tb.BODY_MESH)
    xy = tb._shifted((.72, -.22))
    body = spec.worldbody.add_body(name="loose_screw", pos=[xy[0]+dx, xy[1]+dy, .015], quat=[np.cos(angle/2),0,0,np.sin(angle/2)])
    body.add_freejoint()
    # M8 x 32 socket cap envelope, simplified smooth shaft and cylindrical head.
    for name, x, rad, half in [('shaft', 0., .004, .016), ('head', -.020, .0065, .004)]:
        body.add_geom(name=name, type=mj.mjtGeom.mjGEOM_CYLINDER, pos=[x,0,0], quat=[.70710678,0,.70710678,0],
                      size=[rad,half], density=7800, friction=[.6,.005,.0001], rgba=[.32,.34,.36,1])
    m = spec.compile()
    m.vis.quality.shadowsize = 1024
    m.vis.quality.offsamples = 0
    return m

def pads(m,d):
    ids = [m.geom('gripper/'+name+'_pad1').id for name in ('left','right')]
    centers = d.geom_xpos[ids]
    extents = [np.abs(d.geom_xmat[i].reshape(3,3)[2]) @ m.geom_size[i] for i in ids]
    pos = centers.mean(axis=0)
    pos[2] -= np.mean(extents)
    return ids, pos

def clearance(m,d,parts):
    bounds=[]
    for i in parts:
        a = d.geom_xmat[i].reshape(3,3)[2,2]
        r,h = m.geom_size[i,:2]
        bounds.append(d.geom_xpos[i,2] - abs(a)*h - np.sqrt(max(0,1-a*a))*r)
    return min(bounds)

def estimate(m, d, renderer, out, background):
    # Static, empty-table reference in the same camera and lighting. Shadow-free
    # images keep the projected shadow from biasing the apparent object axis.
    camera = m.camera('right').id
    option = mj.MjvOption()
    def expose():
        renderer.update_scene(d, camera='right', scene_option=option)
        renderer.scene.flags[mj.mjtRndFlag.mjRND_SHADOW] = False
        return renderer.render().copy()
    rgb = expose()
    if background:
        empty = np.array(Image.open(background).convert('RGB'))
    else:
        geoms = [m.geom(k).id for k in ('head', 'shaft')]
        m.geom_group[geoms] = 5
        option.geomgroup[5] = 0
        empty = expose()
        m.geom_group[geoms] = 0
    signal = np.max(np.abs(rgb.astype(int)-empty.astype(int)),axis=2)>12
    v,u = np.nonzero(signal)
    if len(u) < 10:
        raise ValueError(f'Only {len(u)} foreground pixels')
    Image.fromarray(rgb).save(out/'right-input.png')
    Image.fromarray(empty).save(out/'right-background.png')
    Image.fromarray(np.uint8(signal)*255).save(out/'right-difference.png')
    f=180/np.tan(np.deg2rad(m.cam_fovy[camera]/2))
    rays=np.column_stack(((u-319.5)/f,(179.5-v)/f,-np.ones(len(u)))) @ d.cam_xmat[camera].reshape(3,3).T
    eye=d.cam_xpos[camera]
    points=(eye + rays*((.0065-eye[2])/rays[:,2])[:,None])[:,:2]
    mean=points.mean(axis=0)
    centered=points-mean
    axis=np.linalg.svd(centered,full_matrices=False)[2][0]
    distance=centered @ axis
    # Pinch the middle of the shaft/head envelope; either end can be presented.
    target=mean+axis*np.median(distance)
    return target, float(np.arctan2(axis[1],axis[0])), len(u)

def run(args):
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    if args.blind:
        secret=np.random.default_rng(7929)
        args.dx,args.dy=secret.uniform(-.045,.045,2)
        args.angle=secret.uniform(-80,80)
    m=scene(args.dx,args.dy,np.deg2rad(args.angle))
    d=mj.MjData(m)
    d.ctrl[:6]=d.qpos[:6]=tb.HOME_Q
    for _ in range(250): mj.mj_step(m,d)
    mj.mj_forward(m,d)
    site=m.site(tb.GRIPPERFRAME).id
    parts=[m.geom(k).id for k in ('head','shaft')]
    ids,foot=pads(m,d)
    if args.observe:
        with mj.Renderer(m,height=360,width=640) as renderer:
            renderer.update_scene(d,camera='right')
            frame=Image.fromarray(renderer.render())
            frame.save(out/'direct-input.png')
            frame.crop((75,200,235,340)).resize((640,560),Image.Resampling.NEAREST).save(out/'direct-zoom.png')
        return
    initial=d.geom_xpos[parts[0]].copy()
    aim=initial[:2].copy(); axis_angle=0.; pixels=0
    if args.visual:
        with mj.Renderer(m,height=360,width=640) as renderer:
            aim,axis_angle,pixels=estimate(m,d,renderer,out,args.background)
    if args.pixels:
        pixels_array=np.asarray(args.pixels).reshape(3,2)
        camera=m.camera('right').id
        f=180/np.tan(np.deg2rad(m.cam_fovy[camera]/2))
        u,v=pixels_array.T
        rays=np.column_stack(((u-319.5)/f,(179.5-v)/f,-np.ones(len(u)))) @ d.cam_xmat[camera].reshape(3,3).T
        eye=d.cam_xpos[camera]
        world=(eye+rays*((.0065-eye[2])/rays[:,2])[:,None])[:,:2]
        aim=world[0]
        axis_angle=np.arctan2(*(world[2]-world[1])[::-1])
    tip_rot=d.site_xmat[site].reshape(3,3).copy()
    jaw=d.geom_xpos[ids[1]]-d.geom_xpos[ids[0]]
    # Fixed known screw axis in this development scene, exact settled head for the oracle.
    yaw=-np.arctan2(jaw[0],jaw[1])
    a=-yaw+((axis_angle+np.pi/2)%np.pi-np.pi/2)
    rot=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])@tip_rot
    cmd=d.qpos[:6].copy()
    smooth=cmd.copy()
    trace=[]; states=[]; streak=best=peak=0
    stages=[('approach',80,.095,0),('descend',65,args.depth,0),('pinch',40,args.depth,1),('lift',65,.09,1),('hold',52,.09,1)]
    print('settled head',initial,'home pads',foot,'rotation',rot,flush=True)
    for phase,n,z,closed in stages:
        for step in range(n):
            ids,foot=pads(m,d)
            target=np.r_[aim,z]
            J=np.zeros((3,m.nv)); R=np.zeros_like(J)
            mj.mj_jac(m,d,J,R,foot,m.site_bodyid[site])
            curr=d.site_xmat[site].reshape(3,3)
            err_rot=sum(np.cross(curr[:,i],rot[:,i]) for i in range(3))*.5
            A=np.vstack((J[:,:6],R[:,:6]))
            err=np.r_[target-foot,err_rot]
            update=np.linalg.solve(A.T@A+np.eye(6)*.0003,A.T@err)
            delta=np.clip(.35*update+.5*(d.qpos[:6]-cmd),-.045,.045)
            cmd+=delta
            for _ in range(tb.SUBSTEPS):
                smooth+=tb._LOOKAHEAD_ALPHA*(cmd-smooth)
                d.ctrl[:6]=smooth+(tb._ARM_KV/tb._ARM_KP)*delta/tb.CONTROL_DT
                d.ctrl[6]=m.actuator_ctrlrange[6,int(closed)]
                mj.mj_step(m,d)
                c=clearance(m,d,parts)
                touch={p for contact in d.contact for p in ids if p in contact.geom and any(g in contact.geom for g in parts)}
                streak=streak+1 if c>=.02 and len(touch)==2 else 0
                best=max(best,streak); peak=max(peak,c)
                trace.append([round(d.time,4),phase,c,len(touch),streak,*foot])
            states.append(d.qpos.copy())
        print(phase,'pad',foot,'head',d.geom_xpos[parts[0]],'contacts',len(touch),'best',best,flush=True)
    np.save(out/'poses.npy',states)
    (out/'trace.json').write_text(json.dumps(trace))
    report=dict(physics_dt=m.opt.timestep, max_clearance_mm=peak*1000, continuous_two_pad_hold_s=best*m.opt.timestep,success=bool(best*m.opt.timestep>=2),initial_head=initial.tolist(),depth=args.depth,target_xy=aim.tolist(),axis_estimate_deg=float(np.rad2deg(axis_angle)),vision_pixels=pixels,scene=[args.dx,args.dy,args.angle],phase_steps=stages,frames=len(states),mass_kg=float(m.body_mass[m.body('loose_screw').id]))
    (out/'result.json').write_text(json.dumps(report,indent=2))
    print(report,flush=True)

def render(out):
    m=scene(); d=mj.MjData(m); poses=np.load(out/'poses.npy')
    renderer=mj.Renderer(m,height=360,width=640)
    head=m.geom('head').id
    d.qpos[:]=poses[0]; mj.mj_forward(m,d)
    cam=mj.MjvCamera(); cam.lookat[:]=d.geom_xpos[head]+[0,0,.052]; cam.distance=.34;cam.azimuth=130;cam.elevation=-18
    for name in ['orbit','side','wrist','close']:
        (out/name).mkdir(exist_ok=True)
    for k,q in enumerate(poses[::2]):
        d.qpos[:]=q; mj.mj_forward(m,d)
        for name in ['orbit','side','wrist','close']:
            renderer.update_scene(d,camera=cam if name=='close' else name)
            Image.fromarray(renderer.render()).save(out/name/f'{k:04d}.jpg',quality=90)
    renderer.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path); parser.add_argument('--depth',type=float,default=.0015)
    parser.add_argument('--blind',action='store_true'); parser.add_argument('--observe',action='store_true')
    parser.add_argument('--pixels',type=float,nargs=6)
    parser.add_argument('--background', type=Path)
    parser.add_argument('--visual',action='store_true')
    for name in ['dx','dy','angle']: parser.add_argument('--'+name,type=float,default=0.)
    parser.add_argument('--render',action='store_true')
    args=parser.parse_args()
    render(args.output) if args.render else run(args)
