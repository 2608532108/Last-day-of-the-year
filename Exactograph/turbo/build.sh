#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${DIAL_SDK:-/tmp/sdk}"
bt="${BUILD_TOOLS:-$sdk/android-16}"
platform="${ANDROID_JAR:-$sdk/android-36/android.jar}"
key="${DIAL_KEY:-$PWD/build/keys/turbo.p12}"
export DIAL_PASS="${DIAL_PASS:-android}"
host=io.github.u2608532108.turbodial
if [ ! -e "$key" ]; then
  mkdir -p "$(dirname "$key")"
  (umask 077; keytool -genkeypair -keystore "$key" -storepass:env DIAL_PASS -keypass:env DIAL_PASS -alias dial -dname "CN=Exactograph Test" -storetype PKCS12 -keyalg RSA -keysize 3072 -validity 9125)
fi
rm -rf build/{classes,dex,assets,gen,direct,tests} res/drawable-nodpi
mkdir -p build/{classes,dex,assets} ../packages
function package_apk() {
  local src="$1" out="$2";shift 2
  "$bt/aapt2" compile --dir "$src/res" -o build/compiled.zip
  "$bt/aapt2" link -I "$platform" --manifest "$src/AndroidManifest.xml" --min-sdk-version 36 --target-sdk-version 36 -o build/raw.apk build/compiled.zip "$@"
  if [ "$src" = "." ];then (cd build/dex; zip -0 -q -j ../raw.apk classes.dex); fi
  "$bt/zipalign" -f 4 build/raw.apk build/aligned.apk
  "$bt/apksigner" sign --ks "$key" --ks-pass env:DIAL_PASS --v4-signing-enabled false --out "$out" build/aligned.apk
  "$bt/apksigner" verify "$out"
}
python3 compose.py
java -jar "$sdk/wff-validator.jar" 4 build/face/res/raw/watchface.xml 2>&1|tee build/validation.log
grep -q PASSED build/validation.log
apk="$PWD/build/assets/default_watchface.apk"
package_apk build/face "$apk" -0 xml
java -jar "$sdk/memory-footprint.jar" --watch-face "$apk" --report | tee build/usage.json
java -jar "$sdk/push.jar" --apk_path="$apk" --package_name="$host" >build/token.log 2>&1 || { head -c 1300 build/token.log;exit 1; }
python3 - "$sdk" <<'PY'
import re,sys,zipfile,shutil
from pathlib import Path
token=re.search(r'generated token:\s*(\S+)',Path('build/token.log').read_text()).group(1)
Path('res/values').mkdir(exist_ok=True,parents=True)
Path('res/values/token.xml').write_text('<resources><string name="default_wf_token" translatable="false">'+token+'</string></resources>')
dst=Path('res/drawable-nodpi')
dst.mkdir(exist_ok=True)
shutil.copy('build/face/res/drawable-nodpi/preview.png',dst)
shutil.copy('../focus/protocol.xml','res/values')
protocol={'ComplicationData','ComplicationManager','ComplicationProviderService','ComplicationText',
          'ComplicationTextTemplate','ComplicationTextUtils','TimeDependentText','TimeDifferenceText',
          'TimeFormatText','IComplicationManager','IComplicationProvider'}
with zipfile.ZipFile(Path(sys.argv[1])/'wearable.jar') as src,zipfile.ZipFile('build/protocol.jar','w') as z:
    for name in src.namelist():
        if not name.endswith('.class'):continue
        package=name.rsplit('/',1)[0]
        if (package=='android/support/wearable/internal/aidl' or
            (package=='android/support/wearable/complications' and Path(name).stem.split('$')[0] in protocol)):
            z.writestr(name,src.read(name))
# Normal WFF package for firmware with unavailable Watch Face Push. Same signer and provider.
shutil.copytree('build/face','build/direct')
m=Path('build/direct/AndroidManifest.xml')
m.write_text(m.read_text().replace('.watchfacepush.dial','.direct'))
s=Path('build/direct/res/values/strings.xml')
s.write_text(s.read_text().replace('精准时图 · 极速','精准时图 · 极速直装'))
PY
backup=../packages/Exactograph-Turbo-Direct-0.12.0.apk
package_apk build/direct "$backup" -0 xml
"$bt/zipalign" -c 4 "$backup"
"$bt/aapt2" compile --dir res -o build/host.zip
"$bt/aapt2" link -I "$platform" --manifest AndroidManifest.xml --java build/gen --extra-packages android.support.wearable -o build/symbols.apk build/host.zip
java -jar "$sdk/ecj.jar" -8 -encoding UTF-8 -proc:none -nowarn -classpath "$platform:$sdk/wear-sdk.jar:build/protocol.jar" -d build/classes src/*.java build/shared/*.java build/gen/io/github/u2608532108/turbodial/R.java build/gen/android/support/wearable/R.java
"$bt/d8" --min-api 36 --lib "$platform" --classpath "$sdk/wear-sdk.jar" --output build/dex build/protocol.jar $(find build/classes -name '*.class')
out=../packages/Exactograph-Turbo-0.12.0.apk
package_apk . "$out" -A build/assets -0 apk
"$bt/apksigner" verify --verbose "$out"
"$bt/zipalign" -c 4 "$out"
python3 verify.py
(cd ..; sha256sum packages/Exactograph-Turbo-*0.12.0.apk > packages/Turbo-SHA256SUMS)
