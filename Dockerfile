FROM rust:1-bookworm AS respaldo
WORKDIR /build
COPY examples/ros2/rust_relevo/ ./
RUN cargo build --release

FROM ros:jazzy-ros-base AS ros_build
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN apt-get update && apt-get install -y --no-install-recommends python3-colcon-common-extensions ros-jazzy-robot-state-publisher \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /ws
COPY ros2_ws/src/ src/
RUN source /opt/ros/jazzy/setup.bash && colcon build --merge-install --packages-select mlop_brazo

FROM ros:jazzy-ros-base
RUN apt-get update && apt-get install -y --no-install-recommends ros-jazzy-robot-state-publisher \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 mlop && useradd -m -u 10001 -g 10001 mlop \
    && install -d -o mlop -g mlop /run/mlop
COPY --from=respaldo /build/target/release/mlop-ros2-relevo /usr/local/bin/mlop-ros2-relevo
COPY --from=ros_build /ws/install/ /ws/install/
COPY docker/ /demo/
WORKDIR /demo
ENV ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_DOMAIN_ID=41 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/bin/bash", "/demo/iniciar.sh"]
