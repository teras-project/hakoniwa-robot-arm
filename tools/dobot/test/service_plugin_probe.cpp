// Offline experiment for #62. Only the transport and the plant are simulated.
// The one-byte messages here deliberately do not model Dobot wire packets.
#undef NDEBUG
#include "apps/dobot/servo_model.hpp"
#include "runtime/service/async_service_pipeline.hpp"
#include "runtime/service/service_plugin_adapter.hpp"
#include <cassert>
#include <iostream>
#include <utility>

using namespace hakoniwa::robot_runtime;
using namespace hakoniwa::robot_runtime::runtime;
using namespace hakoniwa::dobot;

enum Service { Move, Angle, Stop, Count };

struct HakoRobotPlugin {
    ServoModel model;
    int target = 0;
    bool canceled = false;
};

static const HakoServicePluginV1 probe {
    {sizeof(HakoServicePluginV1), HAKO_SERVICE_PLUGIN_ABI_VERSION, HAKO_PLUGIN_KIND_SERVICE,
        HAKO_SERVICE_PLUGIN_INTERFACE_REVISION, "probe"},
    R"({"service_types":["probe/MovJ","probe/GetAngle","probe/Stop"]})",
    [](const HakoRobotCreateV1* args, char*, size_t) {
        assert(args->actuator_count == 6 && args->service_count == Count);
        auto* robot = new HakoRobotPlugin;
        robot->model.enable();
        return robot;
    },
    [](HakoRobotPlugin* robot) { delete robot; },
    [](HakoRobotPlugin* robot, uint32_t service, const HakoServiceRequestV1* packet) {
        if (packet->size != 1) return 0;
        if (service == Move) robot->target = *static_cast<const unsigned char*>(packet->data);
        return 1;
    },
    [](HakoRobotPlugin* robot, uint32_t service) {
        assert(service == Move);
        robot->canceled = true;
    },
    [](HakoRobotPlugin* robot, const HakoTickV1* tick, const HakoRobotStateV1* state,
       HakoServiceSlotV1* slots, uint32_t count, HakoRobotOutputV1* out, char*, size_t) {
        Joints q, v;
        std::copy_n(state->joints.position, 6, q.begin());
        std::copy_n(state->joints.velocity, 6, v.begin());
        robot->model.observe(q, v, tick->sim_time_ns * 1e-9);
        for (unsigned i = 0; i < count; ++i) {
            if (slots[i].state == HAKO_SERVICE_STATE_IDLE) continue;
            if (slots[i].state == HAKO_SERVICE_STATE_CANCELING) {
                assert(robot->canceled);
                robot->canceled = false;
                slots[i].result = HAKO_SERVICE_RESULT_CANCELED;
                continue;
            }
            // 255 is a test-only deferred admission to exercise cancellation.
            if (i == Move && robot->target == 255) continue;
            if (i == Move) {
                int rc = robot->model.move({double(robot->target)}, true, {}, false);
                assert(rc == 0);
            }
            if (i == Stop) robot->model.stop();
            slots[i].result = HAKO_SERVICE_RESULT_OK;
        }
        auto command = robot->model.command();
        for (unsigned i = 0; i < 6; ++i) {
            out->commands.has_command[i] = 1;
            out->commands.command_type[i] = HAKO_JOINT_COMMAND_POSITION;
            out->commands.value[i] = command[i];
        }
        return 0;
    },
    [](HakoRobotPlugin* robot, uint32_t service, const HakoTickV1*, const HakoRobotStateV1* state,
       const HakoServiceResponseV1* packet) {
        assert(packet->size == 1);
        int value = service == Angle ? std::lround(state->joints.position[0] * 180 / pi)
                                    : service == Move ? robot->target : 0;
        *static_cast<unsigned char*>(packet->data) = value;
        return 1;
    },
    [](HakoRobotPlugin* robot) { *robot = {}; robot->model.enable(); }
};

struct Server : IAsyncServiceServer {
    struct Slot {
        AsyncServiceState state = AsyncServiceState::Idle;
        AsyncServiceEvent event = AsyncServiceEvent::None;
        unsigned char value = 0;
        std::vector<std::pair<AsyncServiceResultCode, int>> replies;
    } slots[Count];

    void send(Service id, unsigned char value = 0) {
        assert(slots[id].state == AsyncServiceState::Idle);
        slots[id].event = AsyncServiceEvent::Request;
        slots[id].value = value;
    }
    AsyncServiceEvent poll(int id) noexcept override {
        auto event = std::exchange(slots[id].event, AsyncServiceEvent::None);
        if (event == AsyncServiceEvent::Request) slots[id].state = AsyncServiceState::Doing;
        if (event == AsyncServiceEvent::Cancel) slots[id].state = AsyncServiceState::Canceling;
        return event;
    }
    std::optional<AsyncServiceState> status(int id) noexcept override { return slots[id].state; }
    bool get_request(int id, std::vector<std::byte>& data) override {
        data = {std::byte{slots[id].value}};
        return true;
    }
    bool reply(int id, AsyncServiceResultCode code, const AsyncServiceResponseWriter& write) override {
        std::byte value{};
        if (!write || !write({&value, 1})) return false;
        slots[id].replies.emplace_back(code, int(value));
        slots[id].state = AsyncServiceState::Idle;
        return true;
    }
};

int main() {
    const plugin::BuiltinPlugin entry{"probe", [] { return &probe.header; }};
    auto library = plugin::PluginLibrary::open_builtin("probe", HAKO_PLUGIN_KIND_SERVICE, {&entry, 1});
    ServicePluginConfig config;
    config.robot = "Dobot";
    config.physics_step_ns = 1000000;
    config.services = {{"MovJ","probe/MovJ"}, {"GetAngle","probe/GetAngle"}, {"Stop","probe/Stop"}};
    RobotState state;
    for (int i = 1; i <= 6; ++i) {
        auto id = "joint" + std::to_string(i);
        config.actuators.push_back({id, ActuatorCommandType::Position, {-6.28, 6.28}});
        state.actuators.push_back({id});
    }
    auto robot = std::make_shared<ServicePlugin>(library, config);
    auto server = std::make_shared<Server>();
    std::vector<std::shared_ptr<AsyncServiceCommandSource>> sources;
    std::vector<AsyncServiceResponsePublisher> publishers;
    for (int i = 0; i < Count; ++i) {
        auto id = config.services[i].name;
        sources.push_back(std::make_shared<AsyncServiceCommandSource>(id, i, server, robot, i));
        publishers.emplace_back(id, sources.back());
    }
    auto source = std::make_shared<RobotServiceSource>("Dobot", sources);
    RobotServiceController controller("Dobot:controller", source, robot);
    auto step = [&](uint64_t ms) {
        RuntimeStepContext tick{ms * 1000, 1000, ms, {}, {}};
        auto result = controller.update(source->poll(tick).input, state, tick);
        assert(result.status.state == ComponentState::Ready && result.commands.size() == 6);
        state.sample_time_usec = tick.simulation_time_usec + 1000;
        for (int i = 0; i < 6; ++i) state.actuators[i].position_rad = result.commands[i].value;
        for (auto& pub : publishers) {
            auto status = pub.publish(state, tick);
            assert(status.state != ComponentState::Error);
        }
        return std::lround(state.actuators[0].position_rad * 180 / pi);
    };

    using Code = AsyncServiceResultCode;
    auto& moves = server->slots[Move].replies;
    server->send(Move, 30);
    assert(step(0) == 0 && moves.size() == 1);
    server->send(Move, 0);
    server->send(Angle);
    assert(step(250) == 15);
    assert(moves.size() == 2 && moves[0] == std::make_pair(Code::Ok, 30)
        && moves[1] == std::make_pair(Code::Ok, 0));
    assert(server->slots[Angle].replies.at(0) == std::make_pair(Code::Ok, 15));
    assert(step(500) == 30 && step(501) == 30 && step(751) == 15 && step(1001) == 0);
    step(1002);

    server->send(Move, 30);
    step(1100);
    server->send(Move, 0);
    assert(step(1350) == 15);
    server->send(Stop);
    assert(step(1351) == 15 && step(2000) == 15 && step(3000) == 15);
    assert(server->slots[Stop].replies.at(0).first == Code::Ok);

    server->send(Move, 255);
    step(3100);
    assert(moves.size() == 4);
    server->slots[Move].event = AsyncServiceEvent::Cancel;
    assert(step(3101) == 15 && moves.size() == 5 && moves.back().first == Code::Canceled);
    server->send(Move, 0);
    step(3200);
    assert(step(3600) == 0 && moves.size() == 6 && moves.back().first == Code::Ok);
    std::cout << "MovJ queue, GetAngle, Stop and cancellation passed\n";
}
