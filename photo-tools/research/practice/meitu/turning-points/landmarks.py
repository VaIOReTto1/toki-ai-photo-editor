"""Fit scale and translation on fixed patches; test on separate patches."""
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares


def template(anchors, center):
    # Coordinates in reference, origin at its upper left boundary.
    steps = np.mgrid[-18:19:2, -18:19:2].reshape(2, -1).T
    return np.asarray(anchors)[:, None, :] + steps + .5 - center


def standardized(y, offsets, params):
    # Only use bilinear point samples to identify positions. Image metrics
    # below use actual decoded pixels or exact area means of subdivisions.
    sx, sy, x, y0 = params
    coords = offsets * np.array([sx, sy]) + np.array([x, y0]) - .5
    values = map_coordinates(y, np.moveaxis(coords[..., ::-1], 2, 0),
                             order=1, mode="constant", cval=0., prefilter=False)
    means = values.mean(axis=1, keepdims=True)
    return (values-means) / values.std(axis=1, keepdims=True).clip(1e-6)


def align(reference, other, info, ref_params, start, margin, snap=False):
    center = np.asarray(info["center"])
    comb = template(info["anchorFit"], center)
    goal = standardized(reference, comb, ref_params)

    def residual(v):
        vals = standardized(other, comb, v)
        return (vals-goal).ravel()

    result = least_squares(residual, start, x_scale=[.004, .004, 1., 1.],
                           bounds=(np.subtract(start, margin), np.add(start, margin)),
                           loss="soft_l1", f_scale=.2, max_nfev=75)
    if not result.success:
        raise ValueError("Landmark optimization did not converge")
    params = result.x
    if snap and np.all(np.abs(params-ref_params)<[.0006, .0006, .12, .12]):
        params = np.array(ref_params)
    def summary(names):
        pos = template(info[names], center)
        a = standardized(reference, pos, ref_params)
        b = standardized(other, pos, params)
        return np.round((a*b).mean(axis=1), 4).tolist()
    # Independent local shifts about the fitted pose. Store the maximum match,
    # never re-fit or change the geometry using the withheld validation set.
    q = template(info['anchorTest'], center)
    a = standardized(reference, q, ref_params)
    off = np.array([(u,v) for u in range(-3, 4) for v in range(-3, 4)])
    cc = np.array([(a*standardized(other, q, params+[0., 0., u, v])).mean(axis=1)
                   for u,v in off])
    return {"transform": np.round(params, 6).tolist(), "fit":summary("anchorFit"),
            "test":summary("anchorTest"), "testNudge":off[np.argmax(cc, axis=0)].tolist()}
