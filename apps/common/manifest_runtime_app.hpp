#pragma once

#include <cstdint>
#include <string>

#include <functional>
#include <memory>
#include "hakoniwa/robot_runtime/runner/runner.hpp"

namespace hakoniwa::robot_arm::apps::common {

struct ManifestRuntimeAppConfig {
    std::string asset_name;
    std::string endpoint_name;
    bool viewer_enabled {true};
    std::uint64_t realtime_sync_cycle_msec {0};
    std::string rpc_service_config;
    std::function<std::unique_ptr<::hakoniwa::robot_runtime::runner::IRunner>(
        const std::string&, const ManifestRuntimeAppConfig&)> create_runner;
};

[[nodiscard]] int run_manifest_runtime_app(
    const std::string& manifest_path,
    const ManifestRuntimeAppConfig& config);

} // namespace hakoniwa::robot_arm::apps::common
