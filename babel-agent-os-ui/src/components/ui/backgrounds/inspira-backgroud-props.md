1.Aurora Background

| Prop Name        | Type      | Default | Description                                                  |
| :--------------- | :-------- | :------ | :----------------------------------------------------------- |
| `class`          | `string`  | `-`     | Additional CSS classes to apply to the component for styling. |
| `radialGradient` | `boolean` | `true`  | Determines whether a radial gradient effect is applied to the background. |

2.Black Hole BackgroundNew

| Prop Name          | Type                       | Default         | Description                                                  |
| :----------------- | :------------------------- | :-------------- | :----------------------------------------------------------- |
| `strokeColor`      | `string`                   | `"#737373"`     | Stroke colour for the concentric discs and radial lines.     |
| `numberOfLines`    | `number`                   | `50`            | Total radial lines emanating from the centre.                |
| `numberOfDiscs`    | `number`                   | `50`            | Total concentric ellipses that form the tunnel.              |
| `particleRGBColor` | `[number, number, number]` | `[255,255,255]` | RGB colour used for the tiny particles flowing into the hole. |
| `class`            | `string`                   | `""`            | Extra utility classes merged onto the root wrapper.          |

3.Bubbles Background

| Prop Name | Type     | Default | Description                                                  |
| :-------- | :------- | :------ | :----------------------------------------------------------- |
| `blur`    | `number` | `0`     | Amount of blur to apply to the background, specified in pixels. |

4.Falling Stars Background

| Prop Name | Type     | Default  | Description                                 |
| :-------- | :------- | :------- | :------------------------------------------ |
| `color`   | `string` | `"#FFF"` | Color of the stars in the starfield.        |
| `count`   | `number` | `200`    | Number of stars displayed in the animation. |

5.Flickering Grid

| Prop Name       | Type     | Default        | Description                            |
| :-------------- | :------- | :------------- | :------------------------------------- |
| `squareSize`    | `number` | `4`            | Size of each square in the grid.       |
| `gridGap`       | `number` | `6`            | Gap between squares in the grid.       |
| `flickerChance` | `number` | `0.3`          | Probability of a square flickering.    |
| `color`         | `string` | `rgb(0, 0, 0)` | Color of the squares.                  |
| `width`         | `number` | `-`            | Width of the canvas.                   |
| `height`        | `number` | `-`            | Height of the canvas.                  |
| `class`         | `string` | `-`            | Additional CSS classes for the canvas. |
| `maxOpacity`    | `number` | `0.2`          | Maximum opacity of the squares.        |

6.Interactive Grid Pattern

| Prop Name          | Type               | Default    | Description                                   |
| :----------------- | :----------------- | :--------- | :-------------------------------------------- |
| `className`        | `string`           | -          | Additional classes for styling the component. |
| `squaresClassName` | `string`           | -          | Additional classes for styling the squares.   |
| `width`            | `number`           | `40`       | Width of the square in pixels.                |
| `height`           | `number`           | `40`       | Height of the square in pixels.               |
| `squares`          | `[number, number]` | `[24, 24]` | Number of squares in the grid pattern.        |

7.Lamp Effect

| Prop Name  | Type     | Default | Description                                    |
| :--------- | :------- | :------ | :--------------------------------------------- |
| `delay`    | `number` | `0.5`   | Delay before the animation starts, in seconds. |
| `duration` | `number` | `0.8`   | Duration of the animation, in seconds.         |
| `class`    | `string` | `""`    | Additional CSS classes for custom styling.     |

8.Liquid BackgroundNew

9.Particle Whirlpool

| Prop Name       | Type     | Default | Description                                                  |
| :-------------- | :------- | :------ | :----------------------------------------------------------- |
| `class`         | `string` | `""`    | Additional CSS classes for custom styling.                   |
| `blur`          | `number` | `0`     | Amount of blur to apply to the background, specified in pixels. |
| `particleCount` | `number` | `2000`  | Number of particles in the whirlpool animation.              |

10.Particles Background

| Prop Name   | Type     | Default | Description                                                  |
| :---------- | :------- | :------ | :----------------------------------------------------------- |
| `color`     | `string` | `#FFF`  | Hexadecimal color code used for particles. Supports 3 or 6 character hex codes. |
| `quantity`  | `number` | `100`   | The number of particles to generate and display on the canvas. |
| `staticity` | `number` | `50`    | Determines how much the particles move based on the mouse's proximity. Higher values reduce movement. |
| `ease`      | `number` | `50`    | Controls the easing effect of particle movement; lower values make particles follow the mouse more closely. |

11.Pattern Background

| Prop Name   | Type                                                         | Default   | Description                                                  |
| :---------- | :----------------------------------------------------------- | :-------- | :----------------------------------------------------------- |
| `animate`   | `boolean`                                                    | `false`   | Set `true` if you want to animate the background.            |
| `direction` | `top` | `bottom` | `left` | `right` | `top-left` | `top-right` | `bottom-left` | `bottom-right` | `top`     | Direction of the animation movement. You can use the const `PATTERN_BACKGROUND_DIRECTION.` |
| `direction` | `grid` | `dot`                                               | `grid`    | Type of pattern. You can use the const `PATTERN_BACKGROUND_VARIANT.` |
| `size`      | `xs` | `sm` | `md` | `lg`                                    | `md`      | Size of the background pattern.                              |
| `mask`      | `ellipse` | `ellipse-top`                                    | `ellipse` | Add a mask over the background pattern. You can use the const `PATTERN_BACKGROUND_MASK.` |
| `speed`     | `number`                                                     | `10000`   | Duration of the animation in `ms`, the bigger it is, the slower the animation. (`20000` slower than `5000`). You can use the const `PATTERN_BACKGROUND_SPEED.` |

12.Ripple

| Prop Name                     | Type     | Default     | Description                                                  |
| :---------------------------- | :------- | :---------- | :----------------------------------------------------------- |
| `baseCircleSize`              | `number` | `210`       | The size of the main circle in pixels.                       |
| `baseCircleOpacity`           | `number` | `0.24`      | The opacity of the main circle.                              |
| `spaceBetweenCircle`          | `number` | `70`        | The space between each ripple circle in pixels.              |
| `circleOpacityDowngradeRatio` | `number` | `0.03`      | The rate at which opacity decreases for each successive ripple circle. |
| `circleClass`                 | `string` | `undefined` | CSS class name(s) for additional styling of circles.         |
| `waveSpeed`                   | `number` | `80`        | The animation speed for the wave effect, measured in ms.     |
| `numberOfCircles`             | `number` | `7`         | The number of ripple circles to render.                      |

13.Snowfall Background

| Prop Name   | Type     | Default | Description                                               |
| :---------- | :------- | :------ | :-------------------------------------------------------- |
| `color`     | `string` | `#FFF`  | Color of the snowflakes in hexadecimal format.            |
| `quantity`  | `number` | `100`   | Number of snowflakes to display.                          |
| `speed`     | `number` | `1`     | Speed at which snowflakes fall.                           |
| `maxRadius` | `number` | `3`     | Maximum radius of snowflakes.                             |
| `minRadius` | `number` | `1`     | Minimum radius of snowflakes.                             |
| `class`     | `string` | `null`  | Additional CSS classes to apply to the container element. |

14.Sparkles

| Prop Name         | Type     | Default     | Description                                                  |
| :---------------- | :------- | :---------- | :----------------------------------------------------------- |
| `background`      | `string` | `'#0d47a1'` | Background color of the container. Use 'transparent' to see through to parent element. |
| `particleColor`   | `string` | `'#ffffff'` | Color of the particles. Accepts any valid CSS color value.   |
| `minSize`         | `number` | `1`         | Minimum size of particles in pixels.                         |
| `maxSize`         | `number` | `3`         | Maximum size of particles in pixels.                         |
| `speed`           | `number` | `4`         | Movement speed multiplier. Higher values create faster movement. |
| `particleDensity` | `number` | `120`       | Number of particles to render. Higher values create denser particle fields. |

15.Tetris

| Prop Name      | Type     | Default | Description                                    |
| :------------- | :------- | :------ | :--------------------------------------------- |
| `class`        | `string` | `""`    | Additional class names to style the component. |
| `base`         | `number` | `10`    | How many blocks do you have in a row.          |
| `square-color` | `string` | `""`    | Square color.                                  |

16.Video TextNew

| Prop Name          | Type                           | Default        | Description                           |
| :----------------- | :----------------------------- | :------------- | :------------------------------------ |
| `src`              | `string`                       | `Required`     | The video source URL.                 |
| `class`            | `string`                       | `""`           | Additional classes for the container. |
| `autoPlay`         | `boolean`                      | `true`         | Whether to autoplay the video.        |
| `muted`            | `boolean`                      | `true`         | Whether to mute the video.            |
| `loop`             | `boolean`                      | `true`         | Whether to loop the video.            |
| `preload`          | `"auto" | "metadata" | "none"` | `"auto"`       | Whether to preload the video.         |
| `fontSize`         | `string | number`              | `"120"`        | Font size for the text mask.          |
| `fontWeight`       | `string | number`              | `"bold"`       | Font weight for the text mask.        |
| `textAnchor`       | `string`                       | `"middle"`     | Text anchor for the text mask.        |
| `dominantBaseline` | `string`                       | `"middle"`     | Dominant baseline for the text mask.  |
| `fontFamily`       | `string`                       | `"sans-serif"` | Font family for the text mask.        |

17.Vortex Background

| Prop Name         | Type     | Default     | Description                                          |
| :---------------- | :------- | :---------- | :--------------------------------------------------- |
| `class`           | `string` |             | Optional className for styling the children wrapper. |
| `containerClass`  | `string` |             | Optional className for styling the container.        |
| `particleCount`   | `number` | `700`       | Number of particles to be generated.                 |
| `rangeY`          | `number` | `100`       | Vertical range for particle movement.                |
| `baseHue`         | `number` | `220`       | Base hue for particle color.                         |
| `baseSpeed`       | `number` | `0.0`       | Base speed for particle movement.                    |
| `rangeSpeed`      | `number` | `1.5`       | Range of speed variation for particles.              |
| `baseRadius`      | `number` | `1`         | Base radius of particles.                            |
| `rangeRadius`     | `number` | `2`         | Range of radius variation for particles.             |
| `backgroundColor` | `string` | `"#000000"` | Background color of the canvas.                      |

18.Warp Background

| Prop Name      | Type     | Default                | Description                               |
| :------------- | :------- | :--------------------- | :---------------------------------------- |
| `perspective`  | `number` | `100`                  | The perspective of the warp animation     |
| `beamsPerSide` | `number` | `3`                    | The number of beams per side              |
| `beamSize`     | `number` | `5`                    | The size of the beams                     |
| `beamDelayMax` | `number` | `3`                    | The maximum delay of the beams in seconds |
| `beamDelayMin` | `number` | `0`                    | The minimum delay of the beams in seconds |
| `beamDuration` | `number` | `3`                    | The duration of the beams                 |
| `gridColor`    | `string` | `"hsl(var(--border))"` | The color of the grid lines               |

19.Wavy Background

| Prop Name        | Type              | Default                                                   | Description                                                |
| :--------------- | :---------------- | :-------------------------------------------------------- | :--------------------------------------------------------- |
| `class`          | `string`          | `-`                                                       | The content to be displayed on top of the wavy background. |
| `containerClass` | `string`          | `-`                                                       | The CSS class to apply to the content container.           |
| `colors`         | `string[]`        | `["#38bdf8", "#818cf8", "#c084fc", "#e879f9", "#22d3ee"]` | The colors of the waves.                                   |
| `waveWidth`      | `number`          | `50`                                                      | The width of the waves.                                    |
| `backgroundFill` | `string`          | `"black"`                                                 | The background color.                                      |
| `blur`           | `number`          | `10`                                                      | The blur effect applied to the waves.                      |
| `speed`          | `"slow" | "fast"` | `"fast"`                                                  | Range of speed variation for particles.                    |
| `waveOpacity`    | `number`          | `0.5`                                                     | Base radius of particles.                                  |
| `[key: string]`  | `any`             | `-`                                                       | Range of radius variation for particles.                   |