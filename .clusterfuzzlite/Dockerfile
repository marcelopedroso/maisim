# ClusterFuzzLite (https://google.github.io/clusterfuzzlite/): the image that builds MaiSim's fuzzers. The base image is
# pinned by digest; MaiSim's code is copied in and fuzz/build.sh builds each fuzz/*_fuzzer.py with atheris.
FROM gcr.io/oss-fuzz-base/base-builder-python@sha256:1acf413501a9ade1fcce38e141845912d816a63c5397a2fa50b279c211ef5151
COPY . $SRC/maisim
WORKDIR $SRC/maisim
COPY .clusterfuzzlite/build.sh $SRC/
