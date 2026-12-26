"""Read-only measurements of decoded files. No aesthetic score or automatic approval."""
import hashlib
import io
import math

import numpy as np
from PIL import Image, ImageCms, ImageOps

ROLES = ('target', 'reference', 'protect')
WEIGHTS = np.array([.2126, .7152, .0722], dtype='float32')


def template():
    return {k: {'label': '', 'rect': []} for k in ROLES}


def validate(regions):
    if not isinstance(regions, dict) or set(regions) != set(ROLES):
        raise ValueError('请分别指定目标、参照和保护区')
    labels, boxes = set(), set()
    for zone in regions.values():
        if not isinstance(zone, dict):
            raise ValueError('区域格式有误')
        label, rect = zone.get('label'), zone.get('rect')
        if not (isinstance(label, str) and label.strip() and isinstance(rect, list)
                and len(rect) == 4 and all(type(x) in (float, int) for x in rect)
                and 0 <= rect[0] < rect[2] <= 1 and 0 <= rect[1] < rect[3] <= 1):
            raise ValueError('每区需有名称和显示方向下的相对坐标 [左,上,右,下]，各值 0 至 1')
        labels.add(label.strip())
        boxes.add(tuple(rect))
    if len(labels) != 3 or len(boxes) != 3:
        raise ValueError('三个区域请分别定位和命名')
    return regions


def profile_kind(im):
    icc = im.info.get('icc_profile')
    if not icc:
        # Explicitly labelled non-sRGB, or HDR transfer metadata, needs manual handling.
        if im.getexif().get(40961, 1) != 1 or 'cicp' in im.info:
            return 'other'
        return 'srgb'
    try:
        name = ImageCms.getProfileName(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip().lower()
    except (OSError, ImageCms.PyCMSError, ValueError):
        return 'other'
    if 'display p3' in name or name in ('p3', 'sp3c'):
        return 'p3'
    return 'srgb' if 'srgb' in name else 'other'


def load(path):
    with Image.open(path) as src:
        if getattr(src, 'n_frames', 1) != 1 or src.mode not in ('RGB', 'L', 'RGBA'):
            raise ValueError('需先核实多帧或非 RGB 文件的显影方式')
        im = ImageOps.exif_transpose(src)
        if im.mode == 'RGBA' and im.getextrema()[3][0] != 255:
            raise ValueError('含透明像素，需另核对合成背景')
        icc = src.info.get('icc_profile')
        name = '无标记，按 sRGB 估读'
        im = im.convert('RGB') if im.mode != 'RGB' else im
        if icc:
            try:
                profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                name = ImageCms.getProfileName(profile).strip()
                # Keep native code values for channel-limit tests. Only compare
                # appearance after converting both images to the same space.
                common = ImageCms.profileToProfile(im, profile, ImageCms.createProfile('sRGB'))
            except (OSError, ImageCms.PyCMSError, ValueError) as exc:
                raise ValueError('不能可靠解读嵌入 ICC，停止比较') from exc
        else:
            common = im
        meta = dict(profile=name, icc=hashlib.sha256(icc).hexdigest() if icc else None,
                    size=list(im.size), format=src.format, orientation=src.getexif().get(274, 1))
        return im, common, meta


def sample(arr):
    rgb = arr.astype('float32')
    y = rgb @ WEIGHTS
    lo, mid, hi = np.percentile(y, [10, 50, 90])
    # At original scale only. Noise and compression can also increase this.
    grad = np.mean([np.abs(np.diff(y, axis=i)).mean() for i in (0, 1)])
    return dict(Y=round(float(mid), 2), span=round(float(hi-lo), 2),
                step=round(float(grad), 2),
                RG=round(float(np.median(rgb[:,:,0]-rgb[:,:,1])), 2),
                GB=round(float(np.median(rgb[:,:,1]-rgb[:,:,2])), 2),
                nearWhitePct=round(float((y >= 245).mean()*100), 2))


def zone_boxes(size, regions, view='对照图'):
    w, h = size
    result = {}
    for role, z in regions.items():
        l, t, r, b = z['rect']
        box = math.floor(l*w), math.floor(t*h), math.ceil(r*w), math.ceil(b*h)
        dx, dy = box[2]-box[0], box[3]-box[1]
        if min(dx, dy) < 2:
            raise ValueError(f'{role} 在{view} {w}×{h} 中仅 {dx}×{dy} 像素，请扩大取样范围至宽高各至少 2 像素')
        result[role] = box
    return result


def zone_samples(im, regions):
    return {role:sample(np.asarray(im.crop(box))) for role,box in zone_boxes(im.size,regions).items()}


def channel_counts(a, b):
    """Native when profiles match. For unlike profiles, report display risk only."""
    counts = np.zeros((5, 3), dtype=np.int64)
    for y in range(0, a.height, 256):
        box = (0, y, a.width, min(y+256, a.height))
        x, z = [np.asarray(im.crop(box)) for im in (a,b)]
        for i, mask in enumerate(((x<255)&(z==255), (x>0)&(z==0),
                                  (x<250)&(z>=250), z==255, z==0)):
            counts[i] += mask.sum(axis=(0,1), dtype=np.int64)
    return dict(zip(('new255','new0','new250plus','total255','total0'), counts.tolist()))


def summary(source, result, regions, *, web=False):
    """A warning is a request to look at the actual image, never a veto by itself."""
    a, x, left = load(source)
    b, y, right = load(result)
    if a.size != b.size:
        raise ValueError('前后尺寸不一致')
    if web and (left['format'] != 'JPEG' or right['format'] != 'JPEG'):
        raise ValueError('网页预览须为同规格 JPEG')
    same = left['icc']==right['icc']
    if not web and left['icc'] and not right['icc']:
        raise ValueError('交付稿丢失原有色彩配置，请保留或明确转换并嵌入 ICC')
    if not web and right['format'] not in ('JPEG','PNG'):
        raise ValueError('交付需使用 PNG 或 JPEG')
    u,v=(a,b) if same else (x,y)
    if not web and not any(
        u.crop((0,t,u.width,min(t+256,u.height))).tobytes()!=
        v.crop((0,t,u.width,min(t+256,u.height))).tobytes()
        for t in range(0,u.height,256)):
        raise ValueError('解码像素与原片相同，请保留原图，不发转格式副本')
    flags=[]
    if not same:
        flags.append('色彩配置改变，检查转换及浓色区，新增通道极值仅代表 sRGB 显示风险')
    if not web and not right['icc']:
        flags.append('无嵌入色彩配置，需核实实际色域')
    limits=channel_counts(a,b) if same else channel_counts(x,y)
    if any(limits['new255']+limits['new0']):
        flags.append('出现新的通道极值，区分灯芯、黑场与有纹理材质')
    if not same:
        # Include actual native totals independent of display-space conversions.
        hist = np.asarray(b.histogram()).reshape(3,256)
        limits['nativeOutput255']=hist[:,255].tolist()
        limits['nativeOutput0']=hist[:,0].tolist()
    before, after = zone_samples(x,regions), zone_samples(y,regions)
    for k in ROLES:
        old,new=before[k],after[k]
        label=regions[k]['label']
        if old['span']>=8 and new['span']<old['span']*.75:
            flags.append(label+'：明暗跨度收窄，复核体积感')
        if new['nearWhitePct']-old['nearWhitePct']>2:
            flags.append(label+'：近白面积增加，检查亮面过渡')
        if not web and old['step']>=1 and not .75 <= new['step']/old['step'] <= 1.35:
            flags.append(label+'：相邻亮度变化异常，核查细纹、锐边和噪点')
    gap=lambda obs: round(obs['target']['Y']-obs['reference']['Y'],2)
    if abs(gap(before))>=8 and abs(gap(after))<abs(gap(before))*.75:
        flags.append('目标与参照的明暗距离明显缩短，检查是否仍有受光方向')
    return dict(source=left,result=right,channelSpace='native' if same else 'sRGB',
                limits=limits,original=before,edited=after,
                targetMinusReference=[gap(before),gap(after)],lookAgain=flags)


def alternatives(folder, candidates, regions):
    """After reveal only. Compare the *same* sampled points, with no preference score."""
    _, orig, _ = load(folder/'original')
    def samples(image):
        if image.size != orig.size:
            raise ValueError('分歧试稿须保持与原片相同的显示尺寸')
        values = {}
        for k, zone in regions.items():
            l,t,r,b = zone['rect']
            w,h = image.size
            box = math.floor(l*w),math.floor(t*h),math.ceil(r*w),math.ceil(b*h)
            # Sample a fixed lattice for large regions, with no resampling.
            step = max(1,math.ceil(max(box[2]-box[0],box[3]-box[1])/512))
            values[k] = np.asarray(image.crop(box))[::step,::step].astype('float32')
        return values
    src = samples(orig)
    result = {}
    for name in candidates:
        if name=='original':
            continue
        _, image, _ = load(folder/name)
        changes = {}
        for role, patch in samples(image).items():
            diff = patch-src[role]
            med = lambda arr: round(float(np.median(arr)),2)
            y = diff @ WEIGHTS
            changes[role] = dict(dY=med(y),dRG=med(diff[:,:,0]-diff[:,:,1]),
                                 dGB=med(diff[:,:,1]-diff[:,:,2]),
                                 absY90=round(float(np.percentile(abs(y),90)),2))
        result[name] = changes
        del image
    tips = []
    for role in ROLES:
        values = [z[role]['dY'] for z in result.values()]
        if min(values)>0 or max(values)<0:
            tips.append(regions[role]['label']+'的亮度中位变化同向，核实另一路是否真正检验了不同假设')
    return dict(candidates=result,lookAgain=tips)


def local_effect(report, baseline):
    """A change outside the intended target is worth looking at even without clipping."""
    report['withoutLocal'] = baseline
    delta = {role: {key:round(report['edited'][role][key]-baseline[role][key],2)
                    for key in ('Y','RG','GB','span','nearWhitePct','step')}
             for role in ROLES}
    report['localDelta'] = delta
    for role,label in [('reference','参照区'),('protect','保护区')]:
        for keys, metric in [(('Y',),'亮度'),(('RG','GB'),'颜色'),(('span',),'明暗跨度')]:
            peak = max(abs(delta[role][k]) for k in keys)
            if peak >= 1 and peak >= max(abs(delta['target'][k]) for k in keys):
                report['lookAgain'].append(f'开关局部时{label}的{metric}变化不小于目标区，核对边界或干扰物')
    if delta['protect']['nearWhitePct']>1:
        report['lookAgain'].append('局部调整扩大了保护区的近白面积，检查是否有重复提亮')
