# Temporary source lists for the Nova5 ROS service fork until #64.
set(arm_runtime_sources
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/actuator_runtime.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/source/scalar_pdu_command_source.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/source/joint_trajectory_command_source.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/source/joy_command_source.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/controller/scalar_pdu_command_controller.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/controller/joint_trajectory_controller.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/controller/manual_controller.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/controller/hold_controller.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/arbiter/priority_command_arbiter.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/publisher/joint_state_publisher.cpp
    # The Runtime's mobile-base switch (as Urban): MultiDOF body-state outputs
    # (an object's pose, e.g. for a viewer) and the Ackermann parts it brings.
    # A manifest without those components runs as before.
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/publisher/multi_dof_joint_state_publisher.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/source/ackermann_drive_command_source.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/controller/ackermann_controller.cpp
)
set(arm_endpoint_adapter_sources
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/float64_pdu_event_reader.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/joint_state_pdu_writer.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/joint_trajectory_pdu_event_reader.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/joy_pdu_event_reader.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/multi_dof_joint_state_pdu_writer.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/adapters/endpoint/ackermann_drive_pdu_event_reader.cpp
)
set(arm_hakoniwa_runner_sources
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runner/runner_factory.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runner/hakoniwa/hakoniwa_asset_driver.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runner/hakoniwa/hakoniwa_runner.cpp
)
set(arm_manifest_factory_sources
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/factory/manifest_factory.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/factory/manifest_factory_manifest.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_manifest.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_actuator.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_trajectory.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_manual.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_state_output.cpp
    ${HAKO_ROBOT_RUNTIME_SRC_DIR}/runtime/runtime_factory_ackermann.cpp
)
set(arm_legacy_plugin_loader "${HAKO_ROBOT_RUNTIME_SRC_DIR}/plugin/plugin_library.cpp")
