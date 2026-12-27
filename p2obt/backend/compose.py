from pathlib import Path

import astropy.units as u
import numpy as np
import toml
from astropy.coordinates import SkyCoord

from ..config.options import OPTIONS
from .query import query
from .utils import convert_proper_motions, cprint, remove_parenthesis, remove_spaces

TEMPLATE_FILE = Path(__file__).parent.parent / "config" / "templates.toml"
TURBULENCE = {
    10: "10%  (Seeing < 0.6 arcsec, t0 > 5.2 ms)",
    30: "30%  (Seeing < 0.8 arcsec, t0 > 4.1 ms)",
    70: "70%  (Seeing < 1.15 arcsec, t0 > 2.2 ms)",
}
SKY_TRANSPARENCY = {
    "photometric": "Photometric",
    "clear": "Clear",
    "thin": "Variable, thin cirrus",
    "thick": "Variable, thick cirrus",
}


def load_template(
    file: Path,
    header: str,
    sub_header: str | None = None,
    operational_mode: str | None = None,
) -> dict:
    """Loads a template from a (.toml)-file.

    Parameters
    ----------
    file : path
        A (.toml)-file containing templates.
    header : str
        The name of the specific template.
    sub_header : str, optional
        The name of a sub-template. Defaults to `None`.
    operational_mode : str, optional
        The mode in which MATISSE is operated, either
        `"gra4mat"` or `"matisse"`. Defaults to `None`.

    Returns
    -------
    template : dict
        A dictionary that is the template.
    """
    with open(file, "r+", encoding="utf-8") as toml_file:
        if operational_mode is not None:
            return toml.load(toml_file)[operational_mode][header]
        return toml.load(toml_file)[header][sub_header]


def write_dict(file, dictionary: dict) -> None:
    """Iterates over the key and value pairs of a
    dictionary and writes them."""
    for key, value in dictionary.items():
        file.write(f'{key.ljust(40)}"{str(value)}"' + "\n")


def write_ob(ob: dict, ob_name: str, output_dir: Path) -> None:
    """Writes the (.obx)-file to the specified directory"""
    out_file = Path(output_dir) / f"{ob_name}.obx"
    with open(out_file, "w+", encoding="utf-8") as obx_file:
        for dictionary in ob.values():
            if any(isinstance(value, dict) for value in dictionary.values()):
                for sub_dict in dictionary.values():
                    write_dict(obx_file, sub_dict)
                    obx_file.write("\n\n")
            else:
                write_dict(obx_file, dictionary)
                obx_file.write("\n\n")

    cprint(f"Created OB: '{ob_name}'.", "green")


# TODO: 'add_space' makes to many spaces. Fix at some point.
def set_ob_name(
    target: dict | str,
    observation_type: str,
    sci_name: str | None = None,
    tag: str | None = None,
) -> str:
    """Sets the OB's name.

    Parameters
    ----------
    target : dict or str
    observation_type : str
    sci_name : str, optional
    tag : str, Optional

    Returns
    -------
    ob_name : str

    Examples
    --------
    """
    ob_name = f"{observation_type.upper()}"
    if isinstance(target, dict):
        target_name = target["name"]
    else:
        target_name = remove_parenthesis(target)

    ob_name += f"_{remove_spaces(target_name).replace(' ', '_')}"
    if sci_name is not None:
        ob_name += f"_{remove_spaces(sci_name).replace(' ', '_')}"
    return ob_name if tag is None else f"{ob_name}_{tag}"


def get_observation_settings(
    resolution: str, op_mode: str, array: list[str]
) -> tuple[str, float, float, bool]:
    """Gets the observation settings from the `options` corresponding
    to the resolution, operational mode and array configuration.

    Parameters
    ----------
    resolution : str
    op_mode : str
    array : list of str

    Returns
    -------
    resolution : str
    integration_time : float
    central_wl : float
    photometry : bool
    """
    array_type = "uts" if "UTs" in array else "ats"
    photometry = getattr(getattr(OPTIONS.photometry, op_mode), array_type)
    integration_time = getattr(
        getattr(getattr(OPTIONS.dit, op_mode), array_type), resolution
    )
    central_wl = getattr(getattr(getattr(OPTIONS.wl0, op_mode), array_type), resolution)
    return resolution.upper(), integration_time, central_wl, photometry


def format_proper_motions(target: dict) -> tuple[float, float]:
    """Correctly formats the right ascension's and declination's
    proper motions."""
    if np.ma.filled(target.get("pmRA", 0), 0) != 0:
        pmra = np.ma.filled(target["pmRA"], 0)
        pmdec = np.ma.filled(target["pmDE"], 0)
    else:
        pmra, pmdec = target.get("pmra", 0), target.get("pmdec", 0)

    pmra, pmdec = convert_proper_motions(pmra, pmdec)
    if "local.propRa" in target:
        pmra = target.get("local.propRa", 0)

    if "local.propDEC" in target:
        pmdec = target.get("local.propDec", 0)

    return pmra, pmdec


def format_ra_and_dec(target: dict) -> tuple[str, str]:
    """Correctly formats the right ascension and declination."""
    if "local.RA" in target:
        return target["local.RA"], target["local.DEC"]

    coordinates = SkyCoord(f"{target['ra']} {target['dec']}", unit=(u.deg, u.deg))
    ra_hms = coordinates.ra.to_string(unit=u.hourangle, sep=":", pad=True, precision=3)
    dec_dms = coordinates.dec.to_string(sep=":", pad=True, precision=3)
    return ra_hms, dec_dms


def format_fluxes(target: dict) -> tuple[float | None, float | None]:
    """Correctly gets and formats the fluxes from the queried data."""
    flux_lband, flux_nband = None, None
    lband_keys = ["Lflux", "med-Lflux", "W1mag"]
    nband_keys = ["Nflux", "med-Nflux", "W3mag"]

    for lband_key, nband_key in zip(lband_keys, nband_keys):
        if lband_key in target and flux_lband is None:
            flux_lband = target[lband_key]
            if "mag" in lband_key:
                flux_lband = 309.54 * 10.0 ** (-flux_lband / 2.5)

        if nband_key in target and flux_nband is None:
            flux_nband = target[nband_key]
            if "mag" in nband_key:
                flux_nband = 31.674 * 10.0 ** (-flux_nband / 2.5)

    return flux_lband, flux_nband


def fill_header(
    target: dict,
    obs_type: str,
    array: list[str],
    sci_name: str | None = None,
    tag: str | None = None,
) -> dict:
    """Fill header dictionary with the information from the query.

    Parameters
    ----------
    target : dict
    obs_type : str
    array : list of str
    sci_name : str, optional
    tag : str, optional

    Returns
    -------
    header : dict
    """
    header = {}
    header_user = load_template(TEMPLATE_FILE, "header", sub_header="user")
    header_target = load_template(TEMPLATE_FILE, "header", sub_header="target")
    header_constraints = load_template(
        TEMPLATE_FILE, "header", sub_header="constraints"
    )
    header_observation = load_template(
        TEMPLATE_FILE, "header", sub_header="observation"
    )
    ob_name = set_ob_name(target, obs_type, sci_name, tag)
    ra_hms, dec_dms = format_ra_and_dec(target)
    prop_ra, prop_dec = format_proper_motions(target)

    header_user["name"] = ob_name

    # TODO: Implement GS Parallax as well
    user_comments = []
    if "GSdist" in target:
        gs_distance = float(target["GSdist"])
        user_comments.append(f"GS Distance: {gs_distance:.2f} arcsec")

    header_user["userComments"] = ". ".join(user_comments)
    header_target["TARGET.NAME"] = target["name"].replace(" ", "_")
    header_target["ra"], header_target["dec"] = ra_hms, dec_dms
    header_target["propRA"], header_target["propDec"] = prop_ra, prop_dec
    header_observation["OBSERVATION.DESCRIPTION.NAME"] = ob_name

    header_constraints["atm"] = TURBULENCE[OPTIONS.constraints.turbulence]
    header_constraints["sky_transparency"] = SKY_TRANSPARENCY[
        OPTIONS.constraints.transparency
    ]
    header_constraints["watervapour"] = OPTIONS.constraints.pwv
    if "UTs" in array:
        header_constraints["moon_angular_distance"] = 10

    header["user"] = header_user
    header["target"] = header_target
    header["constraints"] = header_constraints
    header["observation"] = header_observation
    return header


def fill_acquisition(
    target: dict, op_mode: str, array: list[str], obs_type: str
) -> dict:
    """Gets the for the operational mode correct acquisition template
    and then fills it in with the information from the query.

    Parameters
    ----------
    target : dict
    op_mode : str
    array : list of str
    obs_type: str

    Returns
    -------
    acquisition : dict
    """
    acquisition = load_template(TEMPLATE_FILE, "acquisition", operational_mode=op_mode)
    if np.ma.filled(target.get("Plx", 0), 0) != 0:
        parallax = np.ma.filled(target["Plx"], 0)
    else:
        parallax = target.get("plx_value", 0)

    acquisition["TEL.TARG.PARALLAX"] = round(float(parallax) / 1e3, 6)
    if "Kmag" in target:
        acquisition["TEL.TARG.MAG.K"] = round(float(np.ma.filled(target["Kmag"], 0)), 2)

    if "Hmag" in target:
        acquisition["TEL.TARG.MAG.H"] = round(float(np.ma.filled(target["Hmag"], 0)), 2)

    flux_lband, flux_nband = format_fluxes(target)
    if flux_lband is not None:
        acquisition["TEL.TARG.FLUX.L"] = round(float(flux_lband), 2)

    if flux_nband is not None:
        acquisition["TEL.TARG.FLUX.N"] = round(float(flux_nband), 2)

    # TODO: Implement the LGS here as well somehow?
    acquisition["COU.NGS.NAME"] = target.get("GSname", "Name")
    if "GSRa" in target:
        acquisition["COU.NGS.ALPHA"] = target["GSRa"]
        acquisition["COU.NGS.DELTA"] = target["GSDec"]
        acquisition["COU.NGS.SOURCE"] = "SETUPFILE"

    acquisition["COU.NGS.PMA"] = float(target.get("GSpropRa", 0.0))
    acquisition["COU.NGS.PMD"] = float(target.get("GSpropDec", 0.0))
    acquisition["COU.NGS.EPOCH"] = float(target.get("GSepoch", 2000.0))
    acquisition["COU.NGS.EQUINOX"] = float(target.get("GSequinox", 2000.0))

    gs_mag = 0.0
    if "Gmag" in target:
        gs_mag = target["Gmag"]
    elif np.ma.filled(target.get("G", 0), 0) != 0:
        gs_mag = target["G"]
    elif "GSmag" in target:
        gs_mag = target["GSmag"]
    elif np.ma.filled(target.get("V", 0), 0) != 0:
        gs_mag = target["V"]
    elif "Vmag" in target:
        gs_mag = target["Vmag"]
    elif "FLUX_V" in target:
        gs_mag = target["FLUX_V"]

    acquisition["COU.NGS.MAG"] = round(float(gs_mag), 2)

    if obs_type == "im":
        obs_type = "imaging"
    elif obs_type == "ts":
        obs_type = "time-series"

    acquisition["ISS.VLTITYPE"] = obs_type
    acquisition["ISS.BASELINE"] = array
    return acquisition


def fill_observation(
    target: dict,
    resolution: str,
    obs_type: str,
    op_type: str,
    array: list[str],
) -> dict:
    """Gets the for the operational mode correct acquisition template
    and then fills it in with the information from the query.

    Parameters
    ----------
    target : dict
    resolution : str
    obs_type : str
    op_type : str
    array : str

    Returns
    -------
    acquisition : dict
    """
    observation = load_template(TEMPLATE_FILE, "observation", operational_mode=op_type)
    resolution, dit, wl0, photometry = get_observation_settings(
        resolution, op_type, array
    )
    obs_type = "SCIENCE" if obs_type == "sci" else "CALIB"
    observation["DPR.CATG"] = obs_type
    observation["INS.DIL.NAME"] = resolution
    observation["DET1.DIT"] = dit
    observation["SEQ.PHOTO.ST"] = "T" if photometry else "F"
    observation["SEQ.DIL.WL0"] = wl0
    return observation


def compose_ob(
    target_name: str,
    ob_kind: str,
    array: list[str],
    mode: str = "st",
    sci_name: str | None = None,
    tag: str | None = None,
    resolution: str = "low",
    obs_type: str = "snapshot",
) -> dict:
    """Composes the dictionary

    Parameters
    ----------
    target_name : str
        The target's name.
    ob_kind : str
        The type of OB. If it is a science target `"sci"` or a calibrator `"cal"`.
    array : list of str
        Determines the array configuration. Possible values are "UTs",
        `"small"`, `"medium"`, `"large"`, `"extended"`.
    mode : str, optional
        The mode of operation for MATISSE. Can be either `"st"`/`"standalone"`
        for the MATISSE-standalone mode or `"gr"`/`"gra4mat"` for GRA4MAT.
        Defaults to `"standalone"`.
    sci_name : str, optional
        The name of the science target. If the OB is a science OB, this
        is None. Defaults to `None`.
    tag : str, optional
        The calibrator tag (L, N or LN). Defaults to `None`.
    resolution : str, optional
        The resolution of the OB. Can be either `"low"`, `"med"` or `"high"`.
    obs_type : str, optional
        The type of the observation. Can be `"snapshot"`, `"ts/time/time series"`,
        or `"im/imaging"`, for `"snapshot"`, `"time-series"`, or `"imaging"` respectively.
        Defaults to `"snapshot"`.

    Returns
    -------
    target : dict
        A dictionary containg all the target's information.
    """
    if any(x not in ["UTs", "small", "medium", "large", "extended"] for x in array):
        raise OSError(
            "Unknown array configuration provided!"
            " Choose from 'UTs', 'small', 'medium',"
            " 'large' or 'extended'."
        )

    ob_kind = ob_kind.lower()
    if ob_kind not in ["sci", "cal"]:
        raise OSError(
            "Unknown observation type provided!"
            " Choose from 'SCI' or 'CAL', for "
            "a science target or a calibrator."
        )

    mode = mode.lower()
    if mode in ["st", "standalone"]:
        mode = "matisse"
    elif mode in ["gr", "gra4mat"]:
        mode = "gra4mat"
    else:
        raise OSError(
            "Unknown operational mode provided!"
            " Choose from 'st'/'standalone' or"
            " 'gr'/'gra4mat'."
        )

    resolution = resolution.lower()
    if resolution not in ["low", "med", "high"]:
        raise OSError(
            "Unknown resolution provided!" " Choose from 'low', 'med' or 'high'."
        )

    target = query(target_name)
    header = fill_header(target, ob_kind, array, sci_name, tag)
    acquisition = fill_acquisition(target, mode, array, obs_type)
    observation = fill_observation(target, resolution, ob_kind, mode, array)
    return {"header": header, "acquisition": acquisition, "observation": observation}
