# ClusterFuzzLite (https://google.github.io/clusterfuzzlite/): the image that builds MaiSim's fuzzers. The base image is
# pinned by digest; MaiSim's code is copied in and fuzz/build.sh builds each fuzz/*_fuzzer.py with atheris.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:62215c08c04ea0ecbcde2fce8ec7f841953914a6213d7c424613d94352f06195
COPY . $SRC/maisim
WORKDIR $SRC/maisim
COPY .clusterfuzzlite/build.sh $SRC/
