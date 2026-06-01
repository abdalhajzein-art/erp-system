from extensions import db
from modules.settings.models.settings_model import Setting


# ============================
# GET SETTING
# ============================
def get_setting(key, default=""):
    setting = Setting.query.filter_by(key=key).first()
    return setting.value if setting else default


# ============================
# SET SETTING
# ============================
def set_setting(key, value):
    setting = Setting.query.filter_by(key=key).first()

    if setting:
        setting.value = value
    else:
        setting = Setting(key=key, value=value)
        db.session.add(setting)

    db.session.commit()
    return True


# ============================
# GET MULTIPLE SETTINGS
# ============================
def get_settings(keys_with_defaults: dict):
    result = {}
    for key, default in keys_with_defaults.items():
        result[key] = get_setting(key, default)
    return result


# ============================
# SET MULTIPLE SETTINGS
# ============================
def set_settings(data: dict):
    for key, value in data.items():
        set_setting(key, value)
    return True