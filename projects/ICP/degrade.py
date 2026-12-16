# this implements T1 degradation levels
# written by Nizar Talty on the 15th of December 2026

import cv2

degrad_levels = {
    # follows {blur, brightness, jpeg quality}
    1: (0.5, -10, 70),
    2: (1.0, -20, 50),
    3: (1.5, -40, 30),
    4: (2.0, -60, 15),
}

def degrade(img, lvl):
    # img is the input
    # lvl is the degration level from L0 (clear) to L4 (max degradation)

    if lvl == 0: return img

    sig, bright, qual =  degrad_levels[lvl]

    # create the degraded img

    img_out=cv2.GaussianBlur(img, (0,0), sigmaX=sig)
    img_out=cv2.convertScaleAbs(img_out, alpha=1.0, beta=bright)

    success_,jpeg=cv2.imencode(".jpg", cv2.cvtColor(img_out, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY,qual])

    if not success_: raise RuntimeError('something failed with jpeg. error source: degrade.py')

    return cv2.cvtColor(cv2.imdecode(jpeg, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)