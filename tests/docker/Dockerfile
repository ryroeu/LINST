ARG BASE=docker.io/library/debian:13-slim
FROM ${BASE}

# Only distro packages enter the image. Source and tests arrive at run time.
RUN set -eu; . /etc/os-release; \
    case "$ID" in \
      debian|ubuntu) \
        apt-get update; \
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
          python3 python3-cryptography python3-gi gir1.2-gtk-4.0 \
          libglib2.0-bin shared-mime-info desktop-file-utils python3-jsonschema \
          dbus-daemon flatpak gir1.2-flatpak-1.0; \
        rm -rf /var/lib/apt/lists/* ;; \
      fedora) \
        dnf install -y --setopt=install_weak_deps=False \
          python3 python3-cryptography python3-gobject gtk4 gobject-introspection \
          glib2 shared-mime-info desktop-file-utils python3-jsonschema \
          dbus-daemon flatpak flatpak-libs; \
        dnf clean all ;; \
      *) exit 1 ;; \
    esac

# D-Bus resolves the peer UID via the account database, even in a test container.
RUN printf '%s\n' 'linst-test:x:10001:' >> /etc/group && \
    printf '%s\n' 'linst-test:x:10001:10001:LINST test:/tmp/home:/bin/false' >> /etc/passwd

# A private virtual display exercises GTK without connecting to a desktop session.
RUN set -eu; . /etc/os-release; \
    case "$ID" in \
      debian|ubuntu) \
        apt-get update; \
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
          xvfb xauth fonts-dejavu-core; \
        rm -rf /var/lib/apt/lists/* ;; \
      fedora) \
        dnf install -y --setopt=install_weak_deps=False \
          xorg-x11-server-Xvfb xorg-x11-xauth dejavu-sans-fonts; \
        dnf clean all ;; \
    esac

# Optional painting probe. Set to 0 for normal development loops.
ARG DOLPHIN_TRIAL=0
RUN set -eu; . /etc/os-release; \
    if [ "$ID" = fedora ] && [ "$DOLPHIN_TRIAL" != 0 ]; then \
      dnf install -y --setopt=install_weak_deps=False \
        dolphin kf6-kservice qt6-qtsvg breeze-icon-theme hicolor-icon-theme \
        openbox xdotool python3-pillow; \
      dnf clean all; \
    fi
ENV LINST_DOLPHIN_TRIAL=${DOLPHIN_TRIAL}
ENV HOME=/tmp/home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/tmp/src
USER 10001:10001
WORKDIR /tmp
