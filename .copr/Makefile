# COPR passes the spec file of the package being built in $(spec).
srpm:
	dnf -y install rpm-build rpmdevtools
	spectool -g -C $(outdir) $(spec)
	cp -p settings/* po/pl.po packaging/*.patch $(outdir)/
	rpmbuild -bs --define "_sourcedir $(outdir)" --define "_srcrpmdir $(outdir)" $(spec)
