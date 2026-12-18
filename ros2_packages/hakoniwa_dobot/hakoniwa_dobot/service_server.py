"""Let ROS launch observe normal termination after upstream teardown on SIGINT."""


def main():
    from hakoniwa_pdu_ros.service_server_node import main as run_server
    from rclpy.executors import ExternalShutdownException

    try:
        return run_server()
    except (KeyboardInterrupt, ExternalShutdownException):
        # The upstream finally block already destroys the node and executor
        # and calls try_shutdown(). Do not shut the context down a second time.
        return 0
