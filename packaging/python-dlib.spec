%undefine _debugsource_packages

Name:           python-dlib
Version:        20.0.1
Release:        1%{?dist}
Summary:        Python bindings for the dlib machine learning toolkit
License:        BSL-1.0
URL:            http://dlib.net
Source0:        %{pypi_source dlib}

BuildRequires:  cmake
BuildRequires:  gcc-c++
BuildRequires:  python3-devel
BuildRequires:  python3dist(pip)
BuildRequires:  python3dist(setuptools)
BuildRequires:  python3dist(wheel)
BuildRequires:  python3dist(packaging)
BuildRequires:  flexiblas-devel
BuildRequires:  libjpeg-turbo-devel
BuildRequires:  libpng-devel

%global _description %{expand:
dlib is a C++ toolkit with machine learning algorithms, including face
detection and face recognition models. This package contains its Python
module.}

%description %_description

%package -n python3-dlib
Summary:        %{summary}

%description -n python3-dlib %_description

%prep
%autosetup -n dlib-%{version}

%build
export DLIB_USE_CUDA=OFF
export DLIB_NO_GUI_SUPPORT=ON
export DLIB_USE_FFMPEG=OFF
export CMAKE_BUILD_PARALLEL_LEVEL=%{_smp_build_ncpus}
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files -l dlib _dlib_pybind11

%check
%pyproject_check_import

%files -n python3-dlib -f %{pyproject_files}

%changelog
* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 20.0.1-1
- First package
