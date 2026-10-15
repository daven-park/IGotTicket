"""Fixed reviewed numeric runtime contract; no arbitrary JVM/config/evidence paths."""
import re

REPOSITORY = '/var/lib/phase7-jfr/repository'
AGENT_OPTIONS = '-javaagent:/opt/phase7/opentelemetry-javaagent.jar'
LEGACY_OPTIONS = AGENT_OPTIONS + ' -XX:FlightRecorderOptions=repository=' + REPOSITORY
OPTIONS = LEGACY_OPTIONS + ',maxchunksize=1m'
ENTRYPOINT = '/opt/phase7/entrypoint.sh'


def profile(value):
    if value is None: return None
    if (not isinstance(value,dict) or set(value) != {'schema_version','enabled','repository','spring_profile','entrypoint_sha256'}
            or type(value['schema_version']) is not int or value['schema_version'] not in (2,3) or value['enabled'] is not True
            or value['repository'] != REPOSITORY or value['spring_profile'] != 'dev'
            or not isinstance(value['entrypoint_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',value['entrypoint_sha256'])):
        raise ValueError('numeric_profile_rejected')
    return dict(value)


def options(value):
    checked=profile(value)
    if checked is None:return AGENT_OPTIONS
    return OPTIONS if checked['schema_version']==3 else LEGACY_OPTIONS


def environment(entries, enabled):
    expected = {'PHASE7_NUMERIC_ENABLED':'true','PHASE7_NUMERIC_REPOSITORY':REPOSITORY,'SPRING_PROFILES_ACTIVE':'dev'} if enabled else {}
    selected={}
    for item in entries:
        name=item['name'];normalized=re.sub('[^a-z0-9]','',name.lower())
        if normalized=='springprofilesactive' and name!='SPRING_PROFILES_ACTIVE':return False
        if normalized.startswith('phase7numeric'):
            if name not in expected or name in selected or 'valueFrom' in item: return False
            selected[name]=item.get('value')
        if enabled and name=='SPRING_PROFILES_ACTIVE':
            if name in selected or 'valueFrom' in item:return False
            selected[name]=item.get('value')
    return selected == expected
