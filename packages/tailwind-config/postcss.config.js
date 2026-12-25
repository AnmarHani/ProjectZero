// PROJECTZERO-PATCH(W8) begin
import tailwindcss from "@tailwindcss/postcss";
import logicalProperties from "./projectzero/logical-properties.js";

export default {
  plugins: [tailwindcss(), logicalProperties()],
};
// PROJECTZERO-PATCH(W8) end
