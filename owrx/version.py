from distutils.version import LooseVersion

_versionstring = "1.2.133"
looseversion = LooseVersion(_versionstring)
openwebrx_version = "v{0}".format(looseversion)

# Which build of this fork is running. deploy/deploy.sh writes owrx/build.py into what it packages,
# with the commit it was built from; a checkout that is started directly has no such file and says
# nothing. It is said in the log as the receiver starts and by "openwebrx --version", so that what
# is on a machine can be told from what is in the repository. What the receiver reports to the
# networks it reports to stays openwebrx_version: those take the version of OpenWebRX+ this fork
# follows, and a string of their own making is not what they are asking for.
try:
    from owrx.build import fork_version
except ImportError:
    fork_version = None

full_version = openwebrx_version if fork_version is None else "{0} ({1})".format(openwebrx_version, fork_version)
