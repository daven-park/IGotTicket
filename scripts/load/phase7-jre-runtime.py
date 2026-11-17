"""Fixed JRE metadata only. Child metadata JVM must not inherit agent/JFR options."""
import re

ROOT='/opt/java/openjdk'
FILES=(ROOT+'/release',ROOT+'/lib/server/libjvm.so')
OPTIONS=('JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','_JAVA_OPTIONS')


def release_metadata(raw):
    if not isinstance(raw,str) or len(raw.encode())>32768:raise ValueError('fixture_jre_release_rejected')
    selected={}
    required={'JAVA_VERSION','JAVA_RUNTIME_VERSION','IMPLEMENTOR','OS_ARCH','OS_NAME'}
    for line in raw.splitlines():
        key,sep,value=line.partition('=')
        if key not in required:continue
        if key in selected or not sep or len(value)<2 or value[0]!='"' or value[-1]!='"':
            raise ValueError('fixture_jre_release_rejected')
        selected[key]=value[1:-1]
    if (set(selected)!=required or not re.fullmatch(r'21(?:\.[0-9]+){1,3}',selected['JAVA_VERSION'])
            or not re.fullmatch(r'21[0-9A-Za-z.+_-]{1,63}',selected['JAVA_RUNTIME_VERSION'])
            or selected['IMPLEMENTOR']!='Eclipse Adoptium' or selected['OS_ARCH']!='x86_64' or selected['OS_NAME']!='Linux'):
        raise ValueError('fixture_jre_release_rejected')
    return {key.lower():value for key,value in selected.items()}


def module_command(container):
    if not isinstance(container,str) or not re.fullmatch(r'phase7-local-[0-9a-f]{8}-app',container):
        raise ValueError('fixture_jre_container_rejected')
    args=['docker','exec',container,'env']
    for name in OPTIONS:args+=['-u',name]
    return args+['java','--list-modules']


def runtime_metadata(container, command):
    modules_args=module_command(container)
    result=release_metadata(command(['docker','exec',container,'cat',FILES[0]]))
    lines=command(['docker','exec',container,'sha256sum',*FILES]).splitlines()
    if len(lines)!=len(FILES):raise ValueError('fixture_jre_checksum_rejected')
    result['file_sha256']={}
    for path,line in zip(FILES,lines):
        match=re.fullmatch(r'([0-9a-f]{64})  '+re.escape(path),line)
        if not match:raise ValueError('fixture_jre_checksum_rejected')
        result['file_sha256'][path]=match[1]
    modules=command(modules_args)
    if len(modules.encode())>32768:raise ValueError('fixture_jre_modules_rejected')
    result['jfr_module_present']=any(re.fullmatch(r'jdk\.jfr@21[0-9A-Za-z.+_-]*',line) for line in modules.splitlines())
    if not result['jfr_module_present']:raise ValueError('fixture_jre_modules_rejected')
    result['metadata_jvm_options_removed']=list(OPTIONS)
    return result
