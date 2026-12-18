# Builds a pretend release for t_update.py, signed with a throwaway test key (never the real one):
# out/rel/ok (version 9.9, one file changed), out/rel/tampered (a file changed after signing),
# out/rel/forged (signed with a different key), out/rel/old (version 1.0).
import os, sys, json, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import release
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
RIG = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(RIG, "out", "rel")
shutil.rmtree(OUT, ignore_errors=True)
def key(name):
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    p = os.path.join(OUT, name + ".pem")
    open(p, "wb").write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return p, k.public_key().public_numbers().n
os.makedirs(OUT)
good, n = key("test"); bad, _ = key("other")
open(os.path.join(OUT, "test_n.txt"), "w").write("%x" % n)
def build(name, version, keyp, tamper=False):
    d = os.path.join(OUT, name); b = os.path.join(d, "board"); os.makedirs(b)
    open(os.path.join(b, "tk_hello.py"), "w").write("SAID = 'hello from %s'\n" % version)      # a new file
    open(os.path.join(b, "trivia.txt"), "w").write("NFL|Updated question?|Yes\n")             # a changed file
    data = release.manifest(b, "c0ffee%s" % name, version)
    open(os.path.join(d, "manifest.json"), "wb").write(data)
    open(os.path.join(d, "manifest.sig"), "w").write(release.sign(data, keyp))
    if tamper:
        open(os.path.join(b, "tk_hello.py"), "a").write("import evil\n")
build("ok", "9.9", good); build("tampered", "9.9", good, True); build("forged", "9.9", bad); build("old", "1.0", good)
print("pretend releases ready")
