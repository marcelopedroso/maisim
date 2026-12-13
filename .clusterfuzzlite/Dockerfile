# ClusterFuzzLite (https://google.github.io/clusterfuzzlite/): the image that builds MaiSim's fuzzers. The base image is
# pinned by digest; MaiSim's code is copied in and fuzz/build.sh builds each fuzz/*_fuzzer.py with atheris.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:082662bb4b0e1e1335bf1856ee2cfeee2198b1bf6f9314b534495f535f354726
COPY . $SRC/maisim
WORKDIR $SRC/maisim
COPY .clusterfuzzlite/build.sh $SRC/
