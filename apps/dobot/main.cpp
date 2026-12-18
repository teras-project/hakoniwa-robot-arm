#include "backend.hpp"
#include "manifest_runtime_app.hpp"
#include "hakoniwa/pdu/endpoint.hpp"
#include <iostream>
#include <map>
#include "factory/manifest_factory_internal.hpp"
#include "runtime/runtime_factory.hpp"
#include "runner/runner_factory.hpp"
#include "hakoniwa/robot_runtime/adapters/endpoint/joint_state_pdu_writer.hpp"
#include "hakoniwa/robot_runtime/adapters/endpoint/multi_dof_joint_state_pdu_writer.hpp"

namespace {
namespace robot = ::hakoniwa::robot_runtime;
namespace common = ::hakoniwa::robot_arm::apps::common;
using namespace hakoniwa::dobot;

// The TCP backend owns the joints. Do not subscribe to direct PDU commands.
class NoScalarInput final : public rt::IFloat64EventReader {
    std::optional<double> take_latest() override { return std::nullopt; }
    void reset() noexcept override {}
};

std::unique_ptr<robot::runner::IRunner> create_dobot_runner(
    const std::string& path, const common::ManifestRuntimeAppConfig& config,
    const std::map<std::string, std::string>& options)
{
    robot::factory::detail::ResolvedManifest manifest;
    rt::RuntimeDefinition definition;
    std::string error;
    if (!robot::factory::detail::resolve_manifest(path, manifest, &error)
        || !rt::resolve_runtime_definition(manifest.runtime_input, definition, &error))
        throw std::invalid_argument(error);

    if (definition.actuators.size() != 6 || !definition.ackermann_controllers.empty()
        || !definition.services.empty())
        throw std::invalid_argument("Expected the six-axis Nova5 manifest without additional services");
    for (int i = 1; i <= 6; ++i) {
        const auto name = "joint" + std::to_string(i);
        if (std::none_of(definition.actuators.begin(), definition.actuators.end(),
                [&](const auto& actuator) {
                    return actuator.component_id == name && actuator.command_type == rt::ActuatorCommandType::Position;
                }))
            throw std::invalid_argument("Missing Nova5 position actuator: " + name);
    }
#if defined(HAKONIWA_ROBOT_RUNTIME_ENABLE_CONTROLLER_PLUGIN) && HAKONIWA_ROBOT_RUNTIME_ENABLE_CONTROLLER_PLUGIN
    if (!definition.plugin_controllers.empty())
        throw std::invalid_argument("Dobot requires exclusive control of the arm");
#endif
    definition.manual_controllers.clear();
    definition.trajectory_controllers.clear();
    auto resources = [definition = std::move(definition), manifest, options, endpoint_name = config.endpoint_name]() {
        auto endpoint = std::make_unique<::hakoniwa::pdu::Endpoint>(
            endpoint_name, HAKO_PDU_ENDPOINT_DIRECTION_INOUT);
        if (endpoint->open(manifest.endpoint_path, manifest.name.c_str()) != HAKO_PDU_ERR_OK)
            throw std::runtime_error("Cannot open Dobot endpoint: " + manifest.endpoint_path);
        auto plant = std::make_shared<robot::adapters::mujoco::MujocoActuatorPlant>(definition);
        auto model = std::make_shared<ServoModel>();
        auto channel = std::make_shared<DobotRpcChannel>(options.at("--service-config"),
            options.at("--rpc-endpoint"), options.contains("--node-id") ? options.at("--node-id") : "dobot_virtual");
        rt::RobotServiceComponents service {
            std::make_shared<DobotRpcSource>(channel),
            std::make_shared<ServoController>(model, channel),
            {std::make_shared<DobotRpcPublisher>(model, channel)}, 30};
        auto runtime = rt::build_runtime(definition, plant,
            [](const auto&) { return std::make_shared<NoScalarInput>(); },
            [&](const auto& output) {
                return std::make_shared<robot::adapters::hakoniwa::JointStatePduWriter>(
                    *endpoint, output.pdu_robot, output.pdu_name);
            }, {}, {}, {},
            [&](const auto& output) {
                return std::make_shared<robot::adapters::hakoniwa::MultiDofJointStatePduWriter>(
                    *endpoint, output.pdu_robot, output.pdu_name);
            },
#if defined(HAKONIWA_ROBOT_RUNTIME_ENABLE_CONTROLLER_PLUGIN) && HAKONIWA_ROBOT_RUNTIME_ENABLE_CONTROLLER_PLUGIN
            nullptr,
#endif
            {std::move(service)});
        return robot::runner::HakoniwaRunnerResources {
            std::move(runtime), std::move(plant), std::move(endpoint), {}, {}};
    };
    return robot::runner::create_hakoniwa_runner(std::move(resources),
        {manifest.name, manifest.pdu_definition_path, config.realtime_sync_cycle_msec});
}
} // namespace

int main(int argc, char** argv) {
    std::map<std::string, std::string> options;
    bool viewer = true;
    for (int i = 1; i < argc; ++i) {
        const std::string key = argv[i];
        if (key == "--no-viewer") { viewer = false; continue; }
        if (i + 1 >= argc || (key != "--manifest" && key != "--service-config"
            && key != "--rpc-endpoint" && key != "--node-id")) {
            std::cerr << "Usage: robot-arm-dobot-asset --manifest FILE --service-config FILE --rpc-endpoint FILE [--node-id NAME] [--no-viewer]\n";
            return 2;
        }
        options[key] = argv[++i];
    }
    for (const auto* key : {"--manifest", "--service-config", "--rpc-endpoint"}) {
        if (options[key].empty()) { std::cerr << "Missing " << key << '\n'; return 2; }
    }
    using namespace hakoniwa::dobot;
    common::ManifestRuntimeAppConfig config;
    config.endpoint_name = "dobot_runtime_endpoint";
    config.viewer_enabled = viewer;
    config.realtime_sync_cycle_msec = 1; // Match wall-time-driven official clients approximately.
    config.create_runner = [options](const auto& path, const auto& app) {
        return create_dobot_runner(path, app, options);
    };
    return ::hakoniwa::robot_arm::apps::common::run_manifest_runtime_app(options["--manifest"], config);
}
