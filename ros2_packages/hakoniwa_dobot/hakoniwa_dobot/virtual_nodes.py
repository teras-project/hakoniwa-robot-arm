"""Preserve upstream teardown when ROS launch forwards a second SIGINT."""

import signal
from contextlib import contextmanager


@contextmanager
def single_interrupt():
    # The terminal can signal the whole group before launch signals each
    # child. A second KeyboardInterrupt can break an endpoint thread join.
    stopping = False

    def interrupt(signum, frame):
        nonlocal stopping
        if not stopping:
            stopping = True
            raise KeyboardInterrupt

    previous = signal.signal(signal.SIGINT, interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


def bridge():
    from hakoniwa_pdu_ros.__main__ import main

    with single_interrupt():
        return main()


def service_server():
    from hakoniwa_pdu_ros.service_server_node import main
    from rclpy.executors import ExternalShutdownException

    with single_interrupt():
        try:
            return main()
        except (KeyboardInterrupt, ExternalShutdownException):
            # The upstream finally block already calls try_shutdown().
            return 0
