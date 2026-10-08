import os

# do not depend on the environment of the machine running the tests;
# set at import time because moira reads the settings when it is imported
os.environ["JWT_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes"
