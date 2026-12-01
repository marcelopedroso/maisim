# ClusterFuzzLite (https://google.github.io/clusterfuzzlite/): the image that builds MaiSim's fuzzers. The base image is
# pinned by digest; MaiSim's code is copied in and fuzz/build.sh builds each fuzz/*_fuzzer.py with atheris.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:52748f7b66a0634eb8a9560322d30f57cbc638fee6a791eb771ae1d488f06ddc
COPY . $SRC/maisim
WORKDIR $SRC/maisim
COPY .clusterfuzzlite/build.sh $SRC/
