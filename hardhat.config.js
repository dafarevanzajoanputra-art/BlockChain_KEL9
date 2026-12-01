const { subtask } = require("hardhat/config");
const { TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD } = require("hardhat/builtin-tasks/task-names");

subtask(TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD, async ({ solcVersion }, hre) => {
    if (solcVersion === "0.8.26") {
        return {
            compilerPath: require.resolve("solc/soljson.js"),
            isSolcJs: true,
            version: solcVersion,
            longVersion: solcVersion,
        };
    }

    return hre.run(TASK_COMPILE_SOLIDITY_GET_SOLC_BUILD, { solcVersion });
});

require("@nomicfoundation/hardhat-toolbox");

module.exports = {
  solidity: {
    version: "0.8.26",
    settings: {
      evmVersion: "cancun",

      modelChecker: {
        engine: "chc",
        targets: [
          "assert",
          "underflow",
          "overflow",
          "divByZero",
          "outOfBounds"
        ],
        timeout: 20000
      }
    }
  }
};
