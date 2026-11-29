# 被测系统构建镜像。
#
# 不直接用 sut/Dockerfile 的原因：
#   1. 它基于 node:24（Debian，约 1.1GB），构建期拉取太慢；
#   2. 我们不想改动上游源码目录，保持 sut/ 与上游 commit 完全一致，
#      这样 README 里的 commit 锁定才有意义。
#
# 基线用 alpine 变体，体积约为 Debian 版的 1/8。
ARG NODE_IMAGE=docker.m.daocloud.io/library/node:24-alpine
FROM ${NODE_IMAGE}

RUN mkdir -p /restful-booker
WORKDIR /restful-booker

COPY sut/package.json sut/package-lock.json ./
# --omit=dev：测试用不到 mocha/chai/supertest，省一半安装时间
RUN npm ci --omit=dev

COPY sut/ ./

ENV NODE_ENV=production
EXPOSE 3001
CMD ["npm", "start"]
