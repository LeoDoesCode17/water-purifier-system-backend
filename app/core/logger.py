import logging


def init_logger():
    logging.basicConfig(
        level=logging.INFO,  # everything else at INFO
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    logging.getLogger("app.core.mqtt").setLevel(
        logging.DEBUG
    )  # this module also shows DEBUG
