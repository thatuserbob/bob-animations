import { Composition, Folder } from "remotion";
import { BobTurnaround, bobTurnaroundSchema } from "./compositions/BobTurnaround";
import { HelloThree, helloThreeSchema } from "./compositions/HelloThree";
import { WalkTest } from "./compositions/WalkTest";
import { PoseTest } from "./compositions/PoseTest";
import { AnimaticData, buildAnimaticData } from "./compositions/AnimaticData";
import { Episode1, ep1Duration, episode1Defaults, episode1Schema } from "./compositions/Episode1";
import { EP1_ACTS } from "./compositions/Episode1/shots";
import { FILM_FPS, FPS, HD, VERTICAL } from "./lib/format";
import { anglesDuration, setPreviewDefaults, setPreviewSchema } from "./sets/preview";
import { ENTRANCE_ANGLES, EntrancePreview } from "./sets/Entrance";
import { STAIRWELL_ANGLES, StairwellPreview } from "./sets/Stairwell";
import { LIVINGROOM_ANGLES, LivingRoomPreview } from "./sets/LivingRoom";
import { STREET_ANGLES, StreetPreview } from "./sets/Street";

const vertical = { fps: FILM_FPS, width: VERTICAL.width, height: VERTICAL.height } as const;

export const Root: React.FC = () => {
  return (
    <>
      <Folder name="BobSets">
        <Composition
          id="SetStreet"
          component={StreetPreview}
          durationInFrames={anglesDuration(STREET_ANGLES, FILM_FPS)}
          {...vertical}
          schema={setPreviewSchema}
          defaultProps={setPreviewDefaults}
        />
        <Composition
          id="SetEntrance"
          component={EntrancePreview}
          durationInFrames={anglesDuration(ENTRANCE_ANGLES, FILM_FPS)}
          {...vertical}
          schema={setPreviewSchema}
          defaultProps={setPreviewDefaults}
        />
        <Composition
          id="SetStairwell"
          component={StairwellPreview}
          durationInFrames={anglesDuration(STAIRWELL_ANGLES, FILM_FPS)}
          {...vertical}
          schema={setPreviewSchema}
          defaultProps={setPreviewDefaults}
        />
        <Composition
          id="SetLivingRoom"
          component={LivingRoomPreview}
          durationInFrames={anglesDuration(LIVINGROOM_ANGLES, FILM_FPS)}
          {...vertical}
          schema={setPreviewSchema}
          defaultProps={setPreviewDefaults}
        />
      </Folder>
      <Folder name="BobEpisode1">
        <Composition
          id="Episode1"
          component={Episode1}
          durationInFrames={ep1Duration([], FILM_FPS)}
          {...vertical}
          schema={episode1Schema}
          defaultProps={episode1Defaults}
        />
        {EP1_ACTS.map((_, a) => (
          <Composition
            key={a}
            id={`Ep1Act${a + 1}`}
            component={Episode1}
            durationInFrames={ep1Duration([a], FILM_FPS)}
            {...vertical}
            schema={episode1Schema}
            defaultProps={{ ...episode1Defaults, labels: true, acts: [a] }}
          />
        ))}
      </Folder>
      <Folder name="BobFilm">
        <Composition id="WalkTest" component={WalkTest} durationInFrames={FILM_FPS * 6} fps={FILM_FPS} width={HD.width} height={HD.height} />
        <Composition
          id="BobTurnaround"
          component={BobTurnaround}
          durationInFrames={FILM_FPS * 8}
          fps={FILM_FPS}
          width={HD.width}
          height={HD.height}
          schema={bobTurnaroundSchema}
          defaultProps={{ hat: "fedora" as const, look: "ink" as const, holding: false }}
        />
      </Folder>
      <Folder name="Dev">
        <Composition
          id="AnimaticData"
          component={AnimaticData}
          durationInFrames={1}
          fps={FILM_FPS}
          width={16}
          height={16}
          defaultProps={{ data: null as unknown }}
          calculateMetadata={() => ({ props: { data: buildAnimaticData(FILM_FPS) } })}
        />
        <Composition id="PoseTest" component={PoseTest} durationInFrames={12} fps={FILM_FPS} width={720} height={720} />
      </Folder>
      <Folder name="Examples">
        <Composition
          id="HelloThree"
          component={HelloThree}
          durationInFrames={FPS * 6}
          fps={FPS}
          width={HD.width}
          height={HD.height}
          schema={helloThreeSchema}
          defaultProps={{ title: "bob animations", color: "#ff5a36" }}
        />
      </Folder>
    </>
  );
};
